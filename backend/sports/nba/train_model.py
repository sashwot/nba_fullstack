import pandas as pd
import numpy as np
import joblib
import argparse
import json
import time
from pathlib import Path
import sys
import requests
from requests import RequestException

from sklearn.model_selection import TimeSeriesSplit, RandomizedSearchCV
from sklearn.metrics import accuracy_score, brier_score_loss, roc_auc_score, log_loss, RocCurveDisplay
from sklearn.base import clone
from xgboost import XGBClassifier

BACKEND_DIR = Path(__file__).resolve().parents[2]
if str(BACKEND_DIR) not in sys.path:
    sys.path.append(str(BACKEND_DIR))

from data_quality.nba_data_quality import (
    CLEAN_DATA_PATH,
    clean_dataframe as clean_nba_dataframe,
    load_cleaned_data as load_cleaned_nba_data,
    save_cleaned_data as save_cleaned_nba_data,
)


MODEL_DIR = BACKEND_DIR / "nba_model"
MODEL_DIR.mkdir(exist_ok=True)


# =====================================================
# LOAD DATA
# =====================================================
# Replace with your historical NBA dataset
# Required example columns:
# date, home_team, away_team,
# home_points, away_points,
# home_rebounds, away_rebounds,
# home_turnovers, away_turnovers
#
# You can also add:
# rest days, injuries, elo, vegas odds, etc.
# =====================================================

DATA_PATH = BACKEND_DIR / "data" / "nba_games.csv"
NBA_SCHEDULE_URL = "https://cdn.nba.com/static/json/staticData/scheduleLeagueV2_1.json"
NBA_BOXSCORE_URLS = [
    "https://nba-prod-us-east-1-mediaops-stats.s3.amazonaws.com/NBA/liveData/boxscore/boxscore_{game_id}.json",
    "https://cdn.nba.com/static/json/liveData/boxscore/boxscore_{game_id}.json",
]


def recent_completed_seasons(count=3, current_year=None):
    current_year = current_year or pd.Timestamp.today().year
    return [
        f"{end_year - 1}-{str(end_year)[-2:]}"
        for end_year in range(current_year - 1, current_year - count - 1, -1)
    ]


DEFAULT_SEASONS = recent_completed_seasons()

REQUIRED_COLUMNS = [
    "date",
    "home_team",
    "away_team",
    "home_points",
    "away_points",
    "home_rebounds",
    "away_rebounds",
    "home_turnovers",
    "away_turnovers",
]

FEATURE_COLS = [
    "home_points_last5",
    "away_points_last5",
    "home_rebounds_last5",
    "away_rebounds_last5",
    "home_turnovers_last5",
    "away_turnovers_last5",
    "home_win_pct_last10",
    "away_win_pct_last10",
    "home_rest_days",
    "away_rest_days",
    "home_elo",
    "away_elo",
]

TEAM_NAME_TO_CODE = {
    "Atlanta Hawks": "ATL",
    "Boston Celtics": "BOS",
    "Brooklyn Nets": "BKN",
    "Charlotte Hornets": "CHA",
    "Chicago Bulls": "CHI",
    "Cleveland Cavaliers": "CLE",
    "Dallas Mavericks": "DAL",
    "Denver Nuggets": "DEN",
    "Detroit Pistons": "DET",
    "Golden State Warriors": "GSW",
    "Houston Rockets": "HOU",
    "Indiana Pacers": "IND",
    "LA Clippers": "LAC",
    "LA Lakers": "LAL",
    "Los Angeles Clippers": "LAC",
    "Los Angeles Lakers": "LAL",
    "Memphis Grizzlies": "MEM",
    "Miami Heat": "MIA",
    "Milwaukee Bucks": "MIL",
    "Minnesota Timberwolves": "MIN",
    "New Orleans Pelicans": "NOP",
    "New York Knicks": "NYK",
    "Oklahoma City Thunder": "OKC",
    "Orlando Magic": "ORL",
    "Philadelphia 76ers": "PHI",
    "Phoenix Suns": "PHX",
    "Portland Trail Blazers": "POR",
    "Sacramento Kings": "SAC",
    "San Antonio Spurs": "SAS",
    "Toronto Raptors": "TOR",
    "Utah Jazz": "UTA",
    "Washington Wizards": "WAS",
}

NBA_STATS_HEADERS = {
    "Host": "stats.nba.com",
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-US,en;q=0.9",
    "Accept-Encoding": "gzip, deflate, br",
    "Connection": "keep-alive",
    "Origin": "https://www.nba.com",
    "Referer": "https://www.nba.com/",
    "x-nba-stats-origin": "stats",
    "x-nba-stats-token": "true",
}

NBA_CDN_HEADERS = {
    "User-Agent": NBA_STATS_HEADERS["User-Agent"],
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-US,en;q=0.9",
    "Connection": "keep-alive",
}


def team_code(team: str) -> str:
    return TEAM_NAME_TO_CODE.get(team, team).upper()


def nba_season_label(date_value) -> str:
    date = pd.Timestamp(date_value)
    end_year = date.year + 1 if date.month >= 10 else date.year
    return f"{end_year - 1}-{str(end_year)[-2:]}"


def clean_nba_games(df: pd.DataFrame) -> pd.DataFrame:
    missing_cols = sorted(set(REQUIRED_COLUMNS) - set(df.columns))
    if missing_cols:
        raise ValueError(
            "nba_games.csv is missing required columns: "
            + ", ".join(missing_cols)
        )

    df = df.copy()
    df["date"] = pd.to_datetime(df["date"], errors="coerce")

    numeric_cols = [
        "home_points",
        "away_points",
        "home_rebounds",
        "away_rebounds",
        "home_turnovers",
        "away_turnovers",
    ]
    for column in numeric_cols:
        df[column] = pd.to_numeric(df[column], errors="coerce")

    df = df.dropna(subset=REQUIRED_COLUMNS)
    df = df.sort_values("date").reset_index(drop=True)
    return df


def boxscore_to_training_row(box_game):
    home_team = box_game.get("homeTeam", {})
    away_team = box_game.get("awayTeam", {})
    home_stats = home_team.get("statistics", {})
    away_stats = away_team.get("statistics", {})

    if not home_stats or not away_stats:
        return None

    return {
        "date": box_game.get("gameEt", box_game.get("gameTimeLocal", ""))[:10],
        "home_team": home_team["teamTricode"],
        "away_team": away_team["teamTricode"],
        "home_points": int(home_stats["points"]),
        "away_points": int(away_stats["points"]),
        "home_rebounds": int(home_stats["reboundsTotal"]),
        "away_rebounds": int(away_stats["reboundsTotal"]),
        "home_turnovers": int(home_stats["turnoversTotal"]),
        "away_turnovers": int(away_stats["turnoversTotal"]),
    }


def season_code(season: str) -> str:
    return season.split("-")[0][-2:]


def game_id_for_regular_season(season: str, game_number: int) -> str:
    return f"002{season_code(season)}{game_number:05d}"


def save_games_csv(df):
    df = df.copy()
    df["date"] = pd.to_datetime(df["date"])
    df = df.drop_duplicates(subset=["date", "home_team", "away_team"])
    df = df.sort_values(["date", "home_team", "away_team"]).reset_index(drop=True)
    df["date"] = df["date"].dt.strftime("%Y-%m-%d")

    DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(DATA_PATH, index=False)
    print(f"Saved {len(df)} games to {DATA_PATH}")

    return df


def fetch_games_from_live_boxscores(max_games=400, timeout=20):
    try:
        from nba_api.live.nba.endpoints import boxscore
    except ImportError as exc:
        raise ImportError(
            "nba_api is not installed. Run `pip install -r requirements.txt` "
            "from the backend virtualenv, then try again."
        ) from exc

    print("Fetching NBA schedule fallback...")
    schedule = requests.get(NBA_SCHEDULE_URL, timeout=timeout).json()
    schedule_season = schedule.get("leagueSchedule", {}).get("seasonYear")

    completed_games = []
    for date_group in schedule.get("leagueSchedule", {}).get("gameDates", []):
        completed_games.extend(
            game for game in date_group.get("games", [])
            if game.get("gameStatus") == 3 and str(game.get("gameId", "")).startswith("002")
        )

    completed_games = sorted(completed_games, key=lambda game: game["gameDateTimeUTC"])
    if max_games:
        completed_games = completed_games[-max_games:]

    print(
        f"Fetching {len(completed_games)} completed {schedule_season} regular-season "
        "box score(s) from nba_api.live..."
    )

    rows = []
    for index, game in enumerate(completed_games, start=1):
        if index == 1 or index % 25 == 0 or index == len(completed_games):
            print(f"Fetched {index}/{len(completed_games)} box scores...")

        try:
            box_game = boxscore.BoxScore(game_id=game["gameId"], timeout=timeout).get_dict()["game"]
        except RequestException as exc:
            print(f"Skipping game {game['gameId']} after box score error: {exc}")
            continue

        row = boxscore_to_training_row(box_game)
        if row:
            rows.append(row)

    df = pd.DataFrame(rows, columns=REQUIRED_COLUMNS)
    if df.empty:
        raise ValueError("NBA Live box score fallback returned no completed games.")

    return df


def fetch_games_from_cdn_boxscores(
    seasons=DEFAULT_SEASONS,
    max_game_id=1300,
    timeout=12,
    pause_seconds=0.03,
    stop_after_consecutive_misses=120,
):
    rows = []

    for season in seasons:
        print(f"Fetching {season} boxscores from NBA CDN...")
        season_rows = []
        consecutive_misses = 0

        for game_number in range(1, max_game_id + 1):
            game_id = game_id_for_regular_season(season, game_number)
            response = None

            for url_template in NBA_BOXSCORE_URLS:
                url = url_template.format(game_id=game_id)
                try:
                    response = requests.get(url, headers=NBA_CDN_HEADERS, timeout=timeout)
                except RequestException as exc:
                    response = None
                    last_error = exc
                    continue

                if response.ok or response.status_code == 404:
                    break

            if response is None:
                consecutive_misses += 1
                if game_number == 1 or consecutive_misses % 25 == 0:
                    print(f"Skipping {game_id} after boxscore request error: {last_error}")
                continue

            if response.status_code == 404:
                consecutive_misses += 1
            elif response.ok:
                try:
                    payload = response.json()
                except ValueError:
                    consecutive_misses += 1
                    continue

                row = boxscore_to_training_row(payload.get("game", {}))
                if row:
                    season_rows.append(row)
                    consecutive_misses = 0
            else:
                consecutive_misses += 1

            if game_number % 100 == 0:
                print(f"{season}: scanned {game_number} game IDs, found {len(season_rows)} games...")

            if season_rows and consecutive_misses >= stop_after_consecutive_misses:
                print(
                    f"{season}: stopping after {consecutive_misses} consecutive missing "
                    f"game IDs at {game_id}."
                )
                break

            if pause_seconds:
                time.sleep(pause_seconds)

        print(f"{season}: fetched {len(season_rows)} completed regular-season games from CDN.")
        rows.extend(season_rows)

    df = pd.DataFrame(rows, columns=REQUIRED_COLUMNS)
    if df.empty:
        raise ValueError("NBA CDN boxscore fallback returned no completed games.")

    return df


def fetch_games_from_nba_api(
    seasons=DEFAULT_SEASONS,
    season_types=("Regular Season",),
    pause_seconds=0.6,
    retries=3,
    timeout=30,
    max_games=400,
    source="auto",
):
    if source == "cdn":
        return fetch_games_from_cdn_boxscores(seasons=seasons, max_game_id=max_games)

    try:
        from nba_api.stats.endpoints import leaguegamelog
    except ImportError as exc:
        raise ImportError(
            "nba_api is not installed. Run `pip install -r requirements.txt` "
            "from the backend virtualenv, then try again."
        ) from exc

    frames = []
    cdn_frames = []

    for season in seasons:
        for season_type in season_types:
            print(f"Fetching {season} {season_type} games from nba_api...")
            fetched = False

            for attempt in range(1, retries + 1):
                try:
                    game_log = leaguegamelog.LeagueGameLog(
                        league_id="00",
                        player_or_team_abbreviation="T",
                        season=season,
                        season_type_all_star=season_type,
                        headers=NBA_STATS_HEADERS,
                        timeout=timeout,
                    )
                    frames.append(game_log.get_data_frames()[0])
                    fetched = True
                    break
                except RequestException as exc:
                    if attempt == retries:
                        print(f"Skipping {season} after stats.nba.com error: {exc}")
                        if source == "auto":
                            try:
                                cdn_frames.append(
                                    fetch_games_from_cdn_boxscores(
                                        seasons=[season],
                                        max_game_id=max_games,
                                    )
                                )
                            except ValueError as fallback_exc:
                                print(f"CDN fallback also failed for {season}: {fallback_exc}")
                        break

                    wait_seconds = pause_seconds * attempt
                    print(
                        f"Fetch attempt {attempt} failed; retrying in "
                        f"{wait_seconds:.1f}s..."
                    )
                    time.sleep(wait_seconds)

            if fetched:
                time.sleep(pause_seconds)

    if not frames and not cdn_frames:
        raise ValueError(
            "No historical NBA data was fetched. Check network access, then rerun "
            "with --refresh-data --fetch-source cdn."
        )

    games = []
    if frames:
        raw = pd.concat(frames, ignore_index=True)
        raw = raw.dropna(subset=["GAME_ID", "GAME_DATE", "MATCHUP", "PTS", "REB", "TOV"])

        for _, game_rows in raw.groupby("GAME_ID"):
            home_rows = game_rows[game_rows["MATCHUP"].str.contains(" vs. ", regex=False)]
            away_rows = game_rows[game_rows["MATCHUP"].str.contains(" @ ", regex=False)]

            if len(home_rows) != 1 or len(away_rows) != 1:
                continue

            home = home_rows.iloc[0]
            away = away_rows.iloc[0]

            games.append({
                "date": home["GAME_DATE"],
                "home_team": home["TEAM_ABBREVIATION"],
                "away_team": away["TEAM_ABBREVIATION"],
                "home_points": int(home["PTS"]),
                "away_points": int(away["PTS"]),
                "home_rebounds": int(home["REB"]),
                "away_rebounds": int(away["REB"]),
                "home_turnovers": int(home["TOV"]),
                "away_turnovers": int(away["TOV"]),
            })

    if cdn_frames:
        games.extend(pd.concat(cdn_frames, ignore_index=True).to_dict(orient="records"))

    df = pd.DataFrame(games, columns=REQUIRED_COLUMNS)
    if df.empty:
        raise ValueError("nba_api returned no completed games for the requested seasons.")

    return save_games_csv(df)


def fetch_todays_completed_games(timeout=30):
    try:
        from nba_api.live.nba.endpoints import boxscore, scoreboard
    except ImportError as exc:
        raise ImportError(
            "nba_api is not installed. Run `pip install -r requirements.txt` "
            "from the backend virtualenv, then try again."
        ) from exc

    try:
        todays_scoreboard = scoreboard.ScoreBoard(timeout=timeout).get_dict()
    except RequestException as exc:
        print(f"Could not fetch today's NBA scoreboard: {exc}")
        return pd.DataFrame(columns=REQUIRED_COLUMNS)

    games = todays_scoreboard.get("scoreboard", {}).get("games", [])
    completed_games = [game for game in games if game.get("gameStatus") == 3]
    live_games = [game for game in games if game.get("gameStatus") != 3]

    if live_games:
        print(
            f"Skipping {len(live_games)} live/scheduled game(s); "
            "training only uses completed games."
        )

    rows = []
    for game in completed_games:
        game_id = game["gameId"]

        try:
            game_boxscore = boxscore.BoxScore(game_id=game_id, timeout=timeout).get_dict()
        except RequestException as exc:
            print(f"Could not fetch box score for game {game_id}: {exc}")
            continue

        row = boxscore_to_training_row(game_boxscore.get("game", {}))
        if row:
            rows.append(row)

    return pd.DataFrame(rows, columns=REQUIRED_COLUMNS)


def add_todays_completed_games(df):
    todays_games = fetch_todays_completed_games()
    if todays_games.empty:
        print("No completed NBA Live games to add today.")
        return df

    combined = pd.concat([df, todays_games], ignore_index=True)
    combined["date"] = pd.to_datetime(combined["date"])
    combined = combined.drop_duplicates(
        subset=["date", "home_team", "away_team"],
        keep="last",
    )
    combined = combined.sort_values(["date", "home_team", "away_team"]).reset_index(drop=True)

    DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    save_df = combined.copy()
    save_df["date"] = save_df["date"].dt.strftime("%Y-%m-%d")
    save_df.to_csv(DATA_PATH, index=False)

    print(f"Added/updated {len(todays_games)} completed NBA Live game(s).")
    return combined


def load_data(
    refresh_data=False,
    seasons=DEFAULT_SEASONS,
    include_today=True,
    max_games=400,
    fetch_source="auto",
):
    if refresh_data or not DATA_PATH.exists() or DATA_PATH.stat().st_size == 0:
        df = fetch_games_from_nba_api(seasons=seasons, max_games=max_games, source=fetch_source)
        if include_today:
            df = add_todays_completed_games(df)
        cleaned_df, _ = clean_nba_dataframe(df)
        save_cleaned_nba_data(cleaned_df)
        return cleaned_df

    if not include_today and CLEAN_DATA_PATH.exists():
        return load_cleaned_nba_data()

    df = pd.read_csv(DATA_PATH)

    if df.empty:
        print(f"{DATA_PATH} has no game rows; fetching data from nba_api...")
        df = fetch_games_from_nba_api(seasons=seasons, source=fetch_source)

    df = clean_nba_games(df)

    if include_today:
        df = add_todays_completed_games(df)
        df, _ = clean_nba_dataframe(df)
        save_cleaned_nba_data(df)
        return df

    cleaned_df, _ = clean_nba_dataframe(df)
    save_cleaned_nba_data(cleaned_df)
    return cleaned_df


# =====================================================
# FEATURE ENGINEERING
# =====================================================


def add_target(df):
    """
    Target:
    1 = home team wins
    0 = away team wins
    """

    df["home_win"] = (
        df["home_points"] > df["away_points"]
    ).astype(int)

    return df



def add_rolling_features(df, window=5):
    """
    Rolling averages prevent leakage and improve predictions.
    """

    stat_cols = [
        "points",
        "rebounds",
        "turnovers"
    ]

    # Home team rolling stats
    for stat in stat_cols:
        home_col = f"home_{stat}"
        away_col = f"away_{stat}"

        df[f"home_{stat}_last{window}"] = (
            df.groupby("home_team")[home_col]
            .transform(lambda x: x.shift(1).rolling(window).mean())
        )

        df[f"away_{stat}_last{window}"] = (
            df.groupby("away_team")[away_col]
            .transform(lambda x: x.shift(1).rolling(window).mean())
        )

    return df



def add_winrate_features(df, window=10):
    """
    Rolling team win percentages.
    """

    df["home_game_win"] = (
        df["home_points"] > df["away_points"]
    ).astype(int)

    df["away_game_win"] = (
        df["away_points"] > df["home_points"]
    ).astype(int)

    df[f"home_win_pct_last{window}"] = (
        df.groupby("home_team")["home_game_win"]
        .transform(lambda x: x.shift(1).rolling(window).mean())
    )

    df[f"away_win_pct_last{window}"] = (
        df.groupby("away_team")["away_game_win"]
        .transform(lambda x: x.shift(1).rolling(window).mean())
    )

    return df



def add_rest_days(df):
    """
    Back-to-back games matter heavily in NBA prediction.
    """

    home_rest = []
    away_rest = []

    home_last_date = {}
    away_last_date = {}

    for _, row in df.iterrows():
        game_date = row["date"]

        home_team = row["home_team"]
        away_team = row["away_team"]

        if home_team in home_last_date:
            days = (game_date - home_last_date[home_team]).days
        else:
            days = 5

        home_rest.append(days)
        home_last_date[home_team] = game_date

        if away_team in away_last_date:
            days = (game_date - away_last_date[away_team]).days
        else:
            days = 5

        away_rest.append(days)
        away_last_date[away_team] = game_date

    df["home_rest_days"] = home_rest
    df["away_rest_days"] = away_rest

    return df


# =====================================================
# SIMPLE ELO SYSTEM
# =====================================================


def add_elo_ratings(df, k=20, initial_rating=1500):
    ratings = {}

    home_elos = []
    away_elos = []

    for _, row in df.iterrows():
        home = row["home_team"]
        away = row["away_team"]

        if home not in ratings:
            ratings[home] = initial_rating

        if away not in ratings:
            ratings[away] = initial_rating

        home_elo = ratings[home]
        away_elo = ratings[away]

        home_elos.append(home_elo)
        away_elos.append(away_elo)

        expected_home = 1 / (
            1 + 10 ** ((away_elo - home_elo) / 400)
        )

        actual_home = int(
            row["home_points"] > row["away_points"]
        )

        ratings[home] += k * (actual_home - expected_home)
        ratings[away] += k * ((1 - actual_home) - (1 - expected_home))

    df["home_elo"] = home_elos
    df["away_elo"] = away_elos

    return df


def calculate_latest_elo_ratings(df, k=20, initial_rating=1500):
    ratings = {}

    for _, row in df.iterrows():
        home = row["home_team"]
        away = row["away_team"]
        ratings.setdefault(home, initial_rating)
        ratings.setdefault(away, initial_rating)

        home_elo = ratings[home]
        away_elo = ratings[away]
        expected_home = 1 / (1 + 10 ** ((away_elo - home_elo) / 400))
        actual_home = int(row["home_points"] > row["away_points"])

        ratings[home] += k * (actual_home - expected_home)
        ratings[away] += k * ((1 - actual_home) - (1 - expected_home))

    return ratings


# =====================================================
# PREPARE TRAINING DATA
# =====================================================


def build_feature_dataset(df):
    original_rows = len(df)

    df = clean_nba_games(df)
    df = add_target(df)
    df = add_rolling_features(df)
    df = add_winrate_features(df)
    df = add_rest_days(df)
    df = add_elo_ratings(df)

    df = df.dropna(subset=FEATURE_COLS + ["home_win"]).reset_index(drop=True)

    if df.empty:
        raise ValueError(
            "Feature engineering produced 0 trainable rows. "
            f"Started with {original_rows} rows, but rolling features need enough "
            "prior games for each team. Add more historical rows to nba_games.csv "
            "or reduce the rolling windows."
        )

    df["season"] = df["date"].map(nba_season_label)
    return df


def transform_nba_training_data(df):
    dataset = build_feature_dataset(df)
    X = dataset[FEATURE_COLS]
    y = dataset["home_win"]
    return X, y, FEATURE_COLS


def transform_nba_prediction_features(df, home_team, away_team, feature_cols=None):
    df = clean_nba_games(df)
    if df.empty:
        raise ValueError("NBA game data is empty. Refresh model data first.")

    feature_cols = feature_cols or FEATURE_COLS
    home = team_code(home_team)
    away = team_code(away_team)
    teams = set(df["home_team"]).union(df["away_team"])

    if home not in teams:
        raise ValueError(f"No game history found for home team: {home_team}")
    if away not in teams:
        raise ValueError(f"No game history found for away team: {away_team}")

    home_games = df[df["home_team"] == home].tail(10)
    away_games = df[df["away_team"] == away].tail(10)

    if len(home_games) < 5 or len(away_games) < 5:
        raise ValueError(
            "Not enough recent home/away history for these teams. Refresh with more games."
        )

    latest_date = df["date"].max()
    last_home_date = df[(df["home_team"] == home) | (df["away_team"] == home)]["date"].max()
    last_away_date = df[(df["home_team"] == away) | (df["away_team"] == away)]["date"].max()
    ratings = calculate_latest_elo_ratings(df)

    features = {
        "home_points_last5": home_games.tail(5)["home_points"].mean(),
        "away_points_last5": away_games.tail(5)["away_points"].mean(),
        "home_rebounds_last5": home_games.tail(5)["home_rebounds"].mean(),
        "away_rebounds_last5": away_games.tail(5)["away_rebounds"].mean(),
        "home_turnovers_last5": home_games.tail(5)["home_turnovers"].mean(),
        "away_turnovers_last5": away_games.tail(5)["away_turnovers"].mean(),
        "home_win_pct_last10": (home_games["home_points"] > home_games["away_points"]).mean(),
        "away_win_pct_last10": (away_games["away_points"] > away_games["home_points"]).mean(),
        "home_rest_days": max(int((latest_date - last_home_date).days), 0),
        "away_rest_days": max(int((latest_date - last_away_date).days), 0),
        "home_elo": ratings.get(home, 1500),
        "away_elo": ratings.get(away, 1500),
    }

    return pd.DataFrame([features])[feature_cols]


prepare_dataset = transform_nba_training_data


def split_train_validation_test(X, y, train_size=0.70, validation_size=0.15):
    if train_size <= 0 or validation_size <= 0 or train_size + validation_size >= 1:
        raise ValueError("train_size and validation_size must leave a non-empty test split.")

    total_rows = len(X)
    train_end = int(total_rows * train_size)
    validation_end = int(total_rows * (train_size + validation_size))

    if train_end < 6 or validation_end <= train_end or validation_end >= total_rows:
        raise ValueError(
            "Not enough rows for a time-ordered train/validation/test split. "
            f"Got {total_rows} trainable rows."
        )

    return (
        X.iloc[:train_end],
        X.iloc[train_end:validation_end],
        X.iloc[validation_end:],
        y.iloc[:train_end],
        y.iloc[train_end:validation_end],
        y.iloc[validation_end:],
    )


def split_time_holdout(X, y, test_size=0.2):
    split_index = int(len(X) * (1 - test_size))

    if split_index < 6 or split_index >= len(X):
        raise ValueError(
            f"Not enough rows for a {test_size:.0%} holdout split. "
            f"Got {len(X)} trainable rows."
        )

    return (
        X.iloc[:split_index],
        X.iloc[split_index:],
        y.iloc[:split_index],
        y.iloc[split_index:],
    )


# =====================================================
# TRAIN MODEL
# =====================================================


def train_model(X, y, full_search=False):
    if len(X) < 6:
        raise ValueError(
            f"Need at least 6 trainable rows for time-series cross-validation; got {len(X)}."
        )

    if y.nunique() < 2:
        raise ValueError(
            "Training target has only one class. Include both home wins and away wins "
            "in nba_games.csv before training."
        )

    model = XGBClassifier(
        objective="binary:logistic",
        eval_metric="logloss",
        random_state=42,
        n_jobs=-1,
        use_label_encoder=False
    )

    if full_search:
        param_grid = {
            "n_estimators": [200, 300, 500],
            "learning_rate": [0.01, 0.03, 0.05],
            "max_depth": [3, 4, 5, 6],
            "subsample": [0.7, 0.8, 1.0],
            "colsample_bytree": [0.7, 0.8, 1.0],
            "min_child_weight": [1, 3, 5],
            "gamma": [0, 0.1, 0.3],
            "reg_alpha": [0, 0.5, 1],
            "reg_lambda": [1, 2, 5]
        }
        n_iter = 20
        n_splits = min(5, len(X) - 1)
    else:
        param_grid = {
            "n_estimators": [75, 125],
            "learning_rate": [0.03, 0.07],
            "max_depth": [3, 4],
            "subsample": [0.8, 1.0],
            "colsample_bytree": [0.8, 1.0],
            "min_child_weight": [1, 3],
            "gamma": [0],
            "reg_alpha": [0],
            "reg_lambda": [1, 2]
        }
        n_iter = 4
        n_splits = min(3, len(X) - 1)

    tscv = TimeSeriesSplit(n_splits=n_splits)

    search = RandomizedSearchCV(
        estimator=model,
        param_distributions=param_grid,
        n_iter=n_iter,
        scoring="roc_auc",
        cv=tscv,
        verbose=2,
        n_jobs=-1,
        random_state=42
    )

    search.fit(X, y)

    print("\nBest Params:")
    print(search.best_params_)

    return search.best_estimator_


# =====================================================
# EVALUATE
# =====================================================


def calibration_summary(y, probs, n_bins=10):
    bins = pd.DataFrame({"actual": y.to_numpy(), "prob": probs})
    bins["bin"] = pd.cut(bins["prob"], bins=np.linspace(0, 1, n_bins + 1), include_lowest=True)
    grouped = bins.groupby("bin", observed=False).agg(
        count=("actual", "size"),
        avg_prob=("prob", "mean"),
        actual_rate=("actual", "mean"),
    )
    grouped = grouped[grouped["count"] > 0].reset_index(drop=True)
    grouped["calibration_gap"] = (grouped["avg_prob"] - grouped["actual_rate"]).abs()
    ece = float((grouped["calibration_gap"] * grouped["count"] / len(bins)).sum())
    return grouped, ece


def prediction_metrics(y, preds, probs):
    metrics = {
        "accuracy": accuracy_score(y, preds),
        "log_loss": log_loss(y, probs),
        "brier": brier_score_loss(y, probs),
    }
    metrics["roc_auc"] = roc_auc_score(y, probs) if y.nunique() > 1 else float("nan")
    _, metrics["ece"] = calibration_summary(y, probs)
    return metrics


def print_metrics(label, metrics):
    print(f"{label:<18} Accuracy: {metrics['accuracy']:.4f}  "
          f"ROC-AUC: {metrics['roc_auc']:.4f}  "
          f"LogLoss: {metrics['log_loss']:.4f}  "
          f"Brier: {metrics['brier']:.4f}  "
          f"ECE: {metrics['ece']:.4f}")


def evaluate_model(model, X, y, plot_roc=False):
    preds = model.predict(X)
    probs = model.predict_proba(X)[:, 1]
    metrics = prediction_metrics(y, preds, probs)

    print("\n===== MODEL PERFORMANCE =====")
    print_metrics("Model", metrics)
    calibration_bins, _ = calibration_summary(y, probs)
    print("\nCalibration bins:")
    print(calibration_bins.to_string(index=False, formatters={
        "avg_prob": "{:.3f}".format,
        "actual_rate": "{:.3f}".format,
        "calibration_gap": "{:.3f}".format,
    }))

    if plot_roc:
        import matplotlib.pyplot as plt

        RocCurveDisplay.from_estimator(model, X, y)
        plt.title("NBA XGBoost ROC Curve")
        plt.plot([0, 1], [0, 1], "k--")
        plt.show()


def evaluate_split(model, X, y, label):
    print(f"\n===== {label} =====")
    print(f"Rows: {len(X)}")
    evaluate_model(model, X, y)


def evaluate_time_holdout(best_model, X_train, X_test, y_train, y_test, refit=True):
    holdout_model = clone(best_model) if refit else best_model
    if refit:
        holdout_model.fit(X_train, y_train)

    print("\n===== TIME HOLDOUT PERFORMANCE =====")
    print(f"Train rows: {len(X_train)}")
    print(f"Test rows : {len(X_test)}")
    evaluate_model(holdout_model, X_test, y_test)

    return holdout_model


def evaluate_baselines(X_train, X_test, y_train, y_test):
    home_prob = float(y_train.mean())
    home_probs = np.full(len(y_test), home_prob)
    home_preds = np.ones(len(y_test), dtype=int)

    elo_probs = 1 / (1 + 10 ** ((X_test["away_elo"] - X_test["home_elo"]) / 400))
    elo_probs = np.clip(elo_probs.to_numpy(), 0.001, 0.999)
    elo_preds = (elo_probs >= 0.5).astype(int)

    print("\n===== BASELINES =====")
    print_metrics("Always home", prediction_metrics(y_test, home_preds, home_probs))
    print_metrics("Elo favorite", prediction_metrics(y_test, elo_preds, elo_probs))


def evaluate_season_backtests(model_template, feature_df):
    seasons = sorted(feature_df["season"].unique())
    results = []

    print("\n===== SEASON BACKTESTS =====")
    for season in seasons[1:]:
        train_df = feature_df[feature_df["season"] < season]
        test_df = feature_df[feature_df["season"] == season]

        if len(train_df) < 20 or len(test_df) < 10 or train_df["home_win"].nunique() < 2:
            continue

        model = clone(model_template)
        X_train = train_df[FEATURE_COLS]
        y_train = train_df["home_win"]
        X_test = test_df[FEATURE_COLS]
        y_test = test_df["home_win"]

        model.fit(X_train, y_train)
        model_probs = model.predict_proba(X_test)[:, 1]
        model_preds = model.predict(X_test)
        model_metrics = prediction_metrics(y_test, model_preds, model_probs)

        home_prob = float(y_train.mean())
        home_metrics = prediction_metrics(
            y_test,
            np.ones(len(y_test), dtype=int),
            np.full(len(y_test), home_prob),
        )

        elo_probs = 1 / (1 + 10 ** ((X_test["away_elo"] - X_test["home_elo"]) / 400))
        elo_probs = np.clip(elo_probs.to_numpy(), 0.001, 0.999)
        elo_metrics = prediction_metrics(y_test, (elo_probs >= 0.5).astype(int), elo_probs)

        print(f"\nSeason {season} | train rows: {len(train_df)} | test rows: {len(test_df)}")
        print_metrics("Model", model_metrics)
        print_metrics("Always home", home_metrics)
        print_metrics("Elo favorite", elo_metrics)

        results.append({
            "season": season,
            "rows": len(test_df),
            **{f"model_{key}": value for key, value in model_metrics.items()},
            **{f"home_{key}": value for key, value in home_metrics.items()},
            **{f"elo_{key}": value for key, value in elo_metrics.items()},
        })

    if not results:
        print("Not enough completed seasons for season backtesting.")
        return pd.DataFrame()

    summary = pd.DataFrame(results)
    weighted = {}
    for prefix in ("model", "home", "elo"):
        for metric in ("accuracy", "roc_auc", "log_loss", "brier", "ece"):
            weighted[f"{prefix}_{metric}"] = np.average(
                summary[f"{prefix}_{metric}"],
                weights=summary["rows"],
            )

    print("\n===== WEIGHTED BACKTEST SUMMARY =====")
    print_metrics("Model", {key.replace("model_", ""): value for key, value in weighted.items() if key.startswith("model_")})
    print_metrics("Always home", {key.replace("home_", ""): value for key, value in weighted.items() if key.startswith("home_")})
    print_metrics("Elo favorite", {key.replace("elo_", ""): value for key, value in weighted.items() if key.startswith("elo_")})
    return summary


# =====================================================
# SAVE MODEL
# =====================================================


def save_model(model, feature_cols):
    model_path = MODEL_DIR / "xgb_model.pkl"
    features_path = MODEL_DIR / "feature_cols.pkl"
    schema_path = MODEL_DIR / "schema.json"
    schema = {
        "version": "1.0.0",
        "sport": "nba",
        "model": "XGBClassifier",
        "target": "home_win",
        "feature_count": len(feature_cols),
        "features": feature_cols,
    }

    joblib.dump(model, model_path)
    joblib.dump(feature_cols, features_path)
    with open(schema_path, "w") as file:
        json.dump(schema, file, indent=2)

    print(f"\nSaved model to: {model_path}")
    print(f"Saved features to: {features_path}")
    print(f"Saved schema to: {schema_path}")


# =====================================================
# MAIN
# =====================================================


def parse_args():
    parser = argparse.ArgumentParser(
        description="Fetch NBA game data, train the prediction model, and save it."
    )
    parser.add_argument(
        "--refresh-data",
        action="store_true",
        help="Fetch fresh historical game data from nba_api before training.",
    )
    parser.add_argument(
        "--seasons",
        nargs="+",
        default=DEFAULT_SEASONS,
        help=(
            "NBA seasons to fetch. Defaults to the last three completed seasons, "
            f"currently: {' '.join(DEFAULT_SEASONS)}."
        ),
    )
    parser.add_argument(
        "--skip-today",
        action="store_true",
        help="Do not append completed games from today's NBA Live scoreboard.",
    )
    parser.add_argument(
        "--full-search",
        action="store_true",
        help="Run the slower, larger hyperparameter search.",
    )
    parser.add_argument(
        "--max-games",
        type=int,
        default=1300,
        help="Maximum regular-season game IDs to scan per season for CDN fallback.",
    )
    parser.add_argument(
        "--fetch-source",
        choices=["auto", "stats", "cdn"],
        default="auto",
        help="Use stats.nba.com, public NBA CDN boxscores, or auto fallback.",
    )
    return parser.parse_args()


def main():
    args = parse_args()

    print("Loading data...")
    df = load_data(
        refresh_data=args.refresh_data,
        seasons=args.seasons,
        include_today=not args.skip_today,
        max_games=args.max_games,
        fetch_source=args.fetch_source,
    )

    print("Engineering features...")
    feature_df = build_feature_dataset(df)
    X = feature_df[FEATURE_COLS]
    y = feature_df["home_win"]
    feature_cols = FEATURE_COLS
    X_train, X_val, X_test, y_train, y_val, y_test = split_train_validation_test(X, y)
    print(
        "Time split rows | "
        f"train: {len(X_train)} ({len(X_train) / len(X):.1%}) | "
        f"validation: {len(X_val)} ({len(X_val) / len(X):.1%}) | "
        f"test: {len(X_test)} ({len(X_test) / len(X):.1%})"
    )

    print("Training model...")
    model = train_model(X_train, y_train, full_search=args.full_search)

    print("Evaluating...")
    evaluate_split(model, X_val, y_val, "VALIDATION PERFORMANCE")
    evaluate_baselines(X_train, X_val, y_train, y_val)
    evaluate_split(model, X_test, y_test, "FINAL TEST PERFORMANCE")
    evaluate_baselines(pd.concat([X_train, X_val]), X_test, pd.concat([y_train, y_val]), y_test)
    evaluate_season_backtests(model, feature_df)

    print("Saving model...")
    final_model = clone(model)
    final_model.fit(pd.concat([X_train, X_val]), pd.concat([y_train, y_val]))
    save_model(final_model, feature_cols)

    print("\nDone.")


if __name__ == "__main__":
    main()
