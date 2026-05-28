import pandas as pd
import numpy as np
import joblib
import argparse
import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys
import requests
from requests import RequestException

from sklearn.model_selection import TimeSeriesSplit, RandomizedSearchCV
from sklearn.metrics import accuracy_score, brier_score_loss, confusion_matrix, roc_auc_score, log_loss, RocCurveDisplay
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
BOXSCORE_CACHE_DIR = BACKEND_DIR / "data" / "nba_boxscores_json"
NBA_SCHEDULE_URL = "https://cdn.nba.com/static/json/staticData/scheduleLeagueV2_1.json"
NBA_BOXSCORE_URLS = [
    "https://nba-prod-us-east-1-mediaops-stats.s3.amazonaws.com/NBA/liveData/boxscore/boxscore_{game_id}.json",
    "https://cdn.nba.com/static/json/liveData/boxscore/boxscore_{game_id}.json",
]


# Function: recent_completed_seasons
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

OPTIONAL_BOXSCORE_COLUMNS = [
    "game_id",
    "home_field_goals_made",
    "away_field_goals_made",
    "home_field_goals_attempted",
    "away_field_goals_attempted",
    "home_three_pointers_made",
    "away_three_pointers_made",
    "home_three_pointers_attempted",
    "away_three_pointers_attempted",
    "home_free_throws_attempted",
    "away_free_throws_attempted",
    "home_rebounds_offensive",
    "away_rebounds_offensive",
    "home_rebounds_defensive",
    "away_rebounds_defensive",
    "home_assists",
    "away_assists",
    "home_minutes",
    "away_minutes",
]

OPTIONAL_NUMERIC_COLUMNS = [
    column for column in OPTIONAL_BOXSCORE_COLUMNS
    if column != "game_id"
]

DATA_COLUMNS = REQUIRED_COLUMNS + OPTIONAL_BOXSCORE_COLUMNS

BASE_FEATURE_COLS = [
    "home_points_last5",
    "away_points_last5",
    "home_allowed_last5",
    "away_allowed_last5",
    "home_point_diff_last5",
    "away_point_diff_last5",
    "point_diff_gap",
    "home_rebounds_last5",
    "away_rebounds_last5",
    "rebound_diff_last5",
    "home_turnovers_last5",
    "away_turnovers_last5",
    "turnover_diff_last5",
    "home_win_pct_last10",
    "away_win_pct_last10",
    "win_pct_diff_last10",
    "home_rest_days",
    "away_rest_days",
    "rest_diff",
    "home_is_back_to_back",
    "away_is_back_to_back",
    "home_elo",
    "away_elo",
    "elo_diff",
]

SPLIT_FEATURE_COLS = [
    "home_home_points_last5",
    "away_away_points_last5",
    "home_home_allowed_last5",
    "away_away_allowed_last5",
    "home_home_point_diff_last5",
    "away_away_point_diff_last5",
    "venue_point_diff_gap",
]

SCHEDULE_FEATURE_COLS = [
    "home_games_3in4",
    "away_games_3in4",
    "home_games_4in6",
    "away_games_4in6",
    "home_prev_game_overtime",
    "away_prev_game_overtime",
    "home_home_stand_length",
    "away_road_trip_length",
    "home_consecutive_road_games",
    "away_consecutive_road_games",
    "home_travel_miles",
    "away_travel_miles",
    "travel_miles_diff",
    "home_timezone_change",
    "away_timezone_change",
    "timezone_change_diff",
    "game_altitude_ft",
    "home_altitude_change_ft",
    "away_altitude_change_ft",
    "altitude_change_diff",
]

OPPONENT_STRENGTH_FEATURE_COLS = [
    "home_margin_last5",
    "away_margin_last5",
    "margin_diff_last5",
    "home_opponent_elo_last5",
    "away_opponent_elo_last5",
    "opponent_elo_diff_last5",
    "home_strength_adjusted_margin_last5",
    "away_strength_adjusted_margin_last5",
    "strength_adjusted_margin_diff_last5",
]

SEASON_TIMING_FEATURE_COLS = [
    "season_month",
    "season_progress",
    "is_late_season",
    "is_post_all_star",
]

BASIC_CONSISTENCY_FEATURE_COLS = [
    "home_points_std_last10",
    "away_points_std_last10",
    "points_consistency_diff",
    "home_margin_std_last10",
    "away_margin_std_last10",
    "margin_consistency_diff",
]

ADVANCED_METRIC_NAMES = [
    "off_rating",
    "def_rating",
    "net_rating",
    "pace",
    "efg_pct",
    "ts_pct",
    "oreb_pct",
    "dreb_pct",
    "ast_ratio",
    "tov_pct",
]

ADVANCED_FEATURE_COLS = [
    feature
    for metric in ADVANCED_METRIC_NAMES
    for feature in (
        f"home_{metric}_last5",
        f"away_{metric}_last5",
        f"{metric}_diff_last5",
    )
]

ADVANCED_CONTEXT_FEATURE_COLS = [
    "home_opponent_def_rating_last5",
    "away_opponent_def_rating_last5",
    "opponent_def_rating_diff_last5",
    "home_net_rating_std_last10",
    "away_net_rating_std_last10",
    "net_rating_consistency_diff",
]

ALWAYS_ON_FEATURE_COLS = (
    BASE_FEATURE_COLS
    + SPLIT_FEATURE_COLS
    + SCHEDULE_FEATURE_COLS
    + OPPONENT_STRENGTH_FEATURE_COLS
    + SEASON_TIMING_FEATURE_COLS
    + BASIC_CONSISTENCY_FEATURE_COLS
)

FEATURE_COLS = ALWAYS_ON_FEATURE_COLS + ADVANCED_FEATURE_COLS + ADVANCED_CONTEXT_FEATURE_COLS
FEATURE_SELECTION_REQUIRED_COLS = ["home_elo", "away_elo"]
FEATURE_SELECTION_CANDIDATE_SIZES = [24, 36, 48, 64, 80]
FEATURE_SELECTION_LOGLOSS_TOLERANCE = 0.003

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

TEAM_MARKET_INFO = {
    "ATL": {"lat": 33.7573, "lon": -84.3963, "tz": -5, "altitude_ft": 1050},
    "BOS": {"lat": 42.3662, "lon": -71.0621, "tz": -5, "altitude_ft": 20},
    "BKN": {"lat": 40.6826, "lon": -73.9754, "tz": -5, "altitude_ft": 30},
    "CHA": {"lat": 35.2251, "lon": -80.8392, "tz": -5, "altitude_ft": 750},
    "CHI": {"lat": 41.8807, "lon": -87.6742, "tz": -6, "altitude_ft": 595},
    "CLE": {"lat": 41.4965, "lon": -81.6882, "tz": -5, "altitude_ft": 650},
    "DAL": {"lat": 32.7905, "lon": -96.8103, "tz": -6, "altitude_ft": 430},
    "DEN": {"lat": 39.7487, "lon": -105.0077, "tz": -7, "altitude_ft": 5280},
    "DET": {"lat": 42.3410, "lon": -83.0550, "tz": -5, "altitude_ft": 600},
    "GSW": {"lat": 37.7680, "lon": -122.3877, "tz": -8, "altitude_ft": 15},
    "HOU": {"lat": 29.7508, "lon": -95.3621, "tz": -6, "altitude_ft": 80},
    "IND": {"lat": 39.7640, "lon": -86.1555, "tz": -5, "altitude_ft": 715},
    "LAC": {"lat": 34.0430, "lon": -118.2673, "tz": -8, "altitude_ft": 305},
    "LAL": {"lat": 34.0430, "lon": -118.2673, "tz": -8, "altitude_ft": 305},
    "MEM": {"lat": 35.1382, "lon": -90.0505, "tz": -6, "altitude_ft": 340},
    "MIA": {"lat": 25.7814, "lon": -80.1870, "tz": -5, "altitude_ft": 10},
    "MIL": {"lat": 43.0451, "lon": -87.9172, "tz": -6, "altitude_ft": 620},
    "MIN": {"lat": 44.9795, "lon": -93.2761, "tz": -6, "altitude_ft": 840},
    "NOP": {"lat": 29.9490, "lon": -90.0821, "tz": -6, "altitude_ft": 0},
    "NYK": {"lat": 40.7505, "lon": -73.9934, "tz": -5, "altitude_ft": 35},
    "OKC": {"lat": 35.4634, "lon": -97.5151, "tz": -6, "altitude_ft": 1200},
    "ORL": {"lat": 28.5392, "lon": -81.3839, "tz": -5, "altitude_ft": 85},
    "PHI": {"lat": 39.9012, "lon": -75.1720, "tz": -5, "altitude_ft": 40},
    "PHX": {"lat": 33.4457, "lon": -112.0712, "tz": -7, "altitude_ft": 1086},
    "POR": {"lat": 45.5316, "lon": -122.6668, "tz": -8, "altitude_ft": 50},
    "SAC": {"lat": 38.5802, "lon": -121.4997, "tz": -8, "altitude_ft": 30},
    "SAS": {"lat": 29.4270, "lon": -98.4375, "tz": -6, "altitude_ft": 650},
    "TOR": {"lat": 43.6435, "lon": -79.3791, "tz": -5, "altitude_ft": 250},
    "UTA": {"lat": 40.7683, "lon": -111.9011, "tz": -7, "altitude_ft": 4226},
    "WAS": {"lat": 38.8981, "lon": -77.0209, "tz": -5, "altitude_ft": 25},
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


# Function: team_code
def team_code(team: str) -> str:
    return TEAM_NAME_TO_CODE.get(team, team).upper()


# Function: nba_season_label
def nba_season_label(date_value) -> str:
    date = pd.Timestamp(date_value)
    end_year = date.year + 1 if date.month >= 10 else date.year
    return f"{end_year - 1}-{str(end_year)[-2:]}"


# Function: team_market_info
def team_market_info(team):
    return TEAM_MARKET_INFO.get(team_code(team), {
        "lat": np.nan,
        "lon": np.nan,
        "tz": np.nan,
        "altitude_ft": 0,
    })


# Function: haversine_miles
def haversine_miles(team_a, team_b):
    info_a = team_market_info(team_a)
    info_b = team_market_info(team_b)
    if any(pd.isna(info[key]) for info in (info_a, info_b) for key in ("lat", "lon")):
        return 0.0

    lat1, lon1, lat2, lon2 = map(
        np.radians,
        [info_a["lat"], info_a["lon"], info_b["lat"], info_b["lon"]],
    )
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = np.sin(dlat / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin(dlon / 2) ** 2
    return float(3958.8 * 2 * np.arcsin(np.sqrt(a)))


# Function: clean_nba_games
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
    ] + [column for column in OPTIONAL_NUMERIC_COLUMNS if column in df.columns]
    for column in numeric_cols:
        df[column] = pd.to_numeric(df[column], errors="coerce")

    df = df.dropna(subset=REQUIRED_COLUMNS)
    df = df.sort_values("date").reset_index(drop=True)
    return df


# Function: stat_number
def stat_number(stats, key):
    value = stats.get(key)
    if value in (None, ""):
        return np.nan

    try:
        return float(value)
    except (TypeError, ValueError):
        return np.nan


# Function: parse_minutes_value
def parse_minutes_value(value):
    if value in (None, ""):
        return np.nan

    if isinstance(value, (int, float)):
        return float(value)

    value = str(value)
    if value.startswith("PT") and "M" in value:
        minute_text = value.split("PT", 1)[1].split("M", 1)[0]
        try:
            return float(minute_text)
        except ValueError:
            return np.nan

    try:
        return float(value)
    except ValueError:
        return np.nan


# Function: boxscore_to_training_row
def boxscore_to_training_row(box_game):
    home_team = box_game.get("homeTeam", {})
    away_team = box_game.get("awayTeam", {})
    home_stats = home_team.get("statistics", {})
    away_stats = away_team.get("statistics", {})

    if not home_stats or not away_stats:
        return None

    return {
        "game_id": box_game.get("gameId"),
        "date": box_game.get("gameEt", box_game.get("gameTimeLocal", ""))[:10],
        "home_team": home_team["teamTricode"],
        "away_team": away_team["teamTricode"],
        "home_points": int(home_stats["points"]),
        "away_points": int(away_stats["points"]),
        "home_rebounds": int(home_stats["reboundsTotal"]),
        "away_rebounds": int(away_stats["reboundsTotal"]),
        "home_turnovers": int(home_stats["turnoversTotal"]),
        "away_turnovers": int(away_stats["turnoversTotal"]),
        "home_field_goals_made": stat_number(home_stats, "fieldGoalsMade"),
        "away_field_goals_made": stat_number(away_stats, "fieldGoalsMade"),
        "home_field_goals_attempted": stat_number(home_stats, "fieldGoalsAttempted"),
        "away_field_goals_attempted": stat_number(away_stats, "fieldGoalsAttempted"),
        "home_three_pointers_made": stat_number(home_stats, "threePointersMade"),
        "away_three_pointers_made": stat_number(away_stats, "threePointersMade"),
        "home_three_pointers_attempted": stat_number(home_stats, "threePointersAttempted"),
        "away_three_pointers_attempted": stat_number(away_stats, "threePointersAttempted"),
        "home_free_throws_attempted": stat_number(home_stats, "freeThrowsAttempted"),
        "away_free_throws_attempted": stat_number(away_stats, "freeThrowsAttempted"),
        "home_rebounds_offensive": stat_number(home_stats, "reboundsOffensive"),
        "away_rebounds_offensive": stat_number(away_stats, "reboundsOffensive"),
        "home_rebounds_defensive": stat_number(home_stats, "reboundsDefensive"),
        "away_rebounds_defensive": stat_number(away_stats, "reboundsDefensive"),
        "home_assists": stat_number(home_stats, "assists"),
        "away_assists": stat_number(away_stats, "assists"),
        "home_minutes": parse_minutes_value(
            home_stats.get("minutesCalculated", home_stats.get("minutes"))
        ),
        "away_minutes": parse_minutes_value(
            away_stats.get("minutesCalculated", away_stats.get("minutes"))
        ),
    }


# Function: season_code
def season_code(season: str) -> str:
    return season.split("-")[0][-2:]


# Function: game_id_for_regular_season
def game_id_for_regular_season(season: str, game_number: int) -> str:
    return f"002{season_code(season)}{game_number:05d}"


# Function: boxscore_cache_path
def boxscore_cache_path(game_id):
    return BOXSCORE_CACHE_DIR / f"{game_id}.json"


# Function: load_cached_boxscore
def load_cached_boxscore(game_id):
    cache_path = boxscore_cache_path(game_id)
    if not cache_path.exists():
        return None

    try:
        with open(cache_path) as file:
            return json.load(file)
    except (OSError, ValueError):
        return None


# Function: save_cached_boxscore
def save_cached_boxscore(game_id, payload):
    BOXSCORE_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    with open(boxscore_cache_path(game_id), "w") as file:
        json.dump(payload, file)


# Function: fetch_cdn_boxscore_payload
def fetch_cdn_boxscore_payload(game_id, timeout=12, use_cache=True):
    if use_cache:
        cached_payload = load_cached_boxscore(game_id)
        if cached_payload:
            return cached_payload, "cache"

    last_error = None
    for url_template in NBA_BOXSCORE_URLS:
        url = url_template.format(game_id=game_id)
        try:
            response = requests.get(url, headers=NBA_CDN_HEADERS, timeout=timeout)
        except RequestException as exc:
            last_error = exc
            continue

        if response.status_code == 404:
            return None, "missing"
        if not response.ok:
            continue

        try:
            payload = response.json()
        except ValueError as exc:
            last_error = exc
            continue

        if use_cache:
            save_cached_boxscore(game_id, payload)
        return payload, "fetched"

    return None, f"error: {last_error}"


# Function: fetch_cdn_training_row
def fetch_cdn_training_row(season, game_number, timeout=12, use_cache=True):
    game_id = game_id_for_regular_season(season, game_number)
    payload, status = fetch_cdn_boxscore_payload(
        game_id,
        timeout=timeout,
        use_cache=use_cache,
    )
    if not payload:
        return game_number, None, status

    return game_number, boxscore_to_training_row(payload.get("game", {})), status


# Function: save_games_csv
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


# Function: fetch_games_from_live_boxscores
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

    df = pd.DataFrame(rows, columns=DATA_COLUMNS)
    if df.empty:
        raise ValueError("NBA Live box score fallback returned no completed games.")

    return df


# Function: fetch_games_from_cdn_boxscores
def fetch_games_from_cdn_boxscores(
    seasons=DEFAULT_SEASONS,
    max_game_id=1300,
    timeout=12,
    pause_seconds=0.03,
    stop_after_consecutive_misses=120,
    max_workers=8,
    use_cache=True,
):
    rows = []

    for season in seasons:
        print(
            f"Fetching {season} boxscores from NBA CDN/S3 "
            f"with {max_workers} worker(s)..."
        )
        season_rows = []
        consecutive_empty_results = 0
        cached_results = 0
        fetched_results = 0
        chunk_size = max(max_workers * 10, stop_after_consecutive_misses)

        for chunk_start in range(1, max_game_id + 1, chunk_size):
            chunk_end = min(chunk_start + chunk_size - 1, max_game_id)
            game_numbers = range(chunk_start, chunk_end + 1)

            with ThreadPoolExecutor(max_workers=max_workers) as executor:
                chunk_results = list(
                    executor.map(
                        lambda game_number: fetch_cdn_training_row(
                            season,
                            game_number,
                            timeout=timeout,
                            use_cache=use_cache,
                        ),
                        game_numbers,
                    )
                )

            chunk_results.sort(key=lambda result: result[0])
            chunk_rows = []
            for _, row, status in chunk_results:
                if row:
                    chunk_rows.append(row)
                if status == "cache":
                    cached_results += 1
                elif status == "fetched":
                    fetched_results += 1

            season_rows.extend(chunk_rows)
            if chunk_rows:
                consecutive_empty_results = 0
            else:
                consecutive_empty_results += len(chunk_results)

            print(
                f"{season}: scanned {chunk_end} game IDs, found {len(season_rows)} games "
                f"(cached {cached_results}, fetched {fetched_results})..."
            )

            if season_rows and consecutive_empty_results >= stop_after_consecutive_misses:
                print(
                    f"{season}: stopping after {consecutive_empty_results} consecutive "
                    f"empty game IDs at {game_id_for_regular_season(season, chunk_end)}."
                )
                break

            if pause_seconds:
                time.sleep(pause_seconds)

        print(f"{season}: fetched {len(season_rows)} completed regular-season games from CDN.")
        rows.extend(season_rows)

    df = pd.DataFrame(rows, columns=DATA_COLUMNS)
    if df.empty:
        raise ValueError("NBA CDN boxscore fallback returned no completed games.")

    return df


# Function: fetch_games_from_nba_api
def fetch_games_from_nba_api(
    seasons=DEFAULT_SEASONS,
    season_types=("Regular Season",),
    pause_seconds=0.6,
    retries=3,
    timeout=30,
    max_games=400,
    source="auto",
    fetch_workers=8,
    use_boxscore_cache=True,
):
    if source == "cdn":
        return save_games_csv(
            fetch_games_from_cdn_boxscores(
                seasons=seasons,
                max_game_id=max_games,
                max_workers=fetch_workers,
                use_cache=use_boxscore_cache,
            )
        )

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
                                        max_workers=fetch_workers,
                                        use_cache=use_boxscore_cache,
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
                "game_id": home["GAME_ID"],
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

    df = pd.DataFrame(games, columns=DATA_COLUMNS)
    if df.empty:
        raise ValueError("nba_api returned no completed games for the requested seasons.")

    return save_games_csv(df)


# Function: fetch_todays_completed_games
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
        return pd.DataFrame(columns=DATA_COLUMNS)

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

    return pd.DataFrame(rows, columns=DATA_COLUMNS)


# Function: add_todays_completed_games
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


# Function: load_data
def load_data(
    refresh_data=False,
    seasons=DEFAULT_SEASONS,
    include_today=True,
    max_games=400,
    fetch_source="auto",
    fetch_workers=8,
    use_boxscore_cache=True,
):
    if refresh_data or not DATA_PATH.exists() or DATA_PATH.stat().st_size == 0:
        df = fetch_games_from_nba_api(
            seasons=seasons,
            max_games=max_games,
            source=fetch_source,
            fetch_workers=fetch_workers,
            use_boxscore_cache=use_boxscore_cache,
        )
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
        df = fetch_games_from_nba_api(
            seasons=seasons,
            source=fetch_source,
            fetch_workers=fetch_workers,
            use_boxscore_cache=use_boxscore_cache,
        )

    df = clean_nba_games(df)

    if include_today:
        df = add_todays_completed_games(df)
        df, _ = clean_nba_dataframe(df)
        save_cleaned_nba_data(df)
        return df

    cleaned_df, _ = clean_nba_dataframe(df)
    save_cleaned_nba_data(cleaned_df)
    return cleaned_df


# Function: audit_nba_data
def audit_nba_data(df, label="NBA data"):
    df = df.copy()
    print(f"\n===== {label.upper()} AUDIT =====")
    print(f"Rows: {len(df)}")

    missing_columns = sorted(set(REQUIRED_COLUMNS) - set(df.columns))
    if missing_columns:
        print(f"Missing required columns: {missing_columns}")
        return

    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    numeric_cols = [
        "home_points",
        "away_points",
        "home_rebounds",
        "away_rebounds",
        "home_turnovers",
        "away_turnovers",
    ] + [column for column in OPTIONAL_NUMERIC_COLUMNS if column in df.columns]
    for column in numeric_cols:
        df[column] = pd.to_numeric(df[column], errors="coerce")

    nulls = df[REQUIRED_COLUMNS].isnull().sum()
    duplicate_games = df.duplicated(subset=["date", "home_team", "away_team"]).sum()
    same_team_rows = (df["home_team"] == df["away_team"]).sum()
    negative_stat_rows = (df[numeric_cols] < 0).any(axis=1).sum()
    zero_score_rows = ((df["home_points"] <= 0) | (df["away_points"] <= 0)).sum()
    future_rows = (df["date"] > pd.Timestamp.today().normalize()).sum()

    print(f"Date range: {df['date'].min()} to {df['date'].max()}")
    print(f"Total required-field nulls: {int(nulls.sum())}")
    print(f"Duplicate games: {int(duplicate_games)}")
    print(f"Same home/away team rows: {int(same_team_rows)}")
    print(f"Negative-stat rows: {int(negative_stat_rows)}")
    print(f"Zero-score rows: {int(zero_score_rows)}")
    print(f"Future-dated rows: {int(future_rows)}")
    available_optional = [column for column in OPTIONAL_NUMERIC_COLUMNS if column in df.columns]
    optional_coverage = (
        float(df[available_optional].notna().mean().mean())
        if available_optional else 0.0
    )
    print(f"Optional advanced boxscore columns present: {len(available_optional)}/{len(OPTIONAL_NUMERIC_COLUMNS)}")
    print(f"Optional advanced boxscore value coverage: {optional_coverage:.1%}")

    season_counts = df["date"].map(nba_season_label).value_counts().sort_index()
    print("Season counts:")
    print(season_counts.to_string())

    issue_count = int(
        nulls.sum()
        + duplicate_games
        + same_team_rows
        + negative_stat_rows
        + zero_score_rows
        + future_rows
    )
    print(f"Audit status: {'PASS' if issue_count == 0 else 'WARN'}")


# Function: select_feature_cols
def select_feature_cols(feature_df):
    active_cols = [column for column in ALWAYS_ON_FEATURE_COLS if column in feature_df.columns]
    enabled_advanced = []

    for column in ADVANCED_FEATURE_COLS + ADVANCED_CONTEXT_FEATURE_COLS:
        if column in feature_df.columns and feature_df[column].notna().any():
            enabled_advanced.append(column)

    if enabled_advanced:
        active_cols.extend(enabled_advanced)

    return active_cols


# Function: audit_feature_dataset
def audit_feature_dataset(feature_df, feature_cols=None):
    feature_cols = feature_cols or select_feature_cols(feature_df)
    print("\n===== NBA FEATURE / LEAKAGE AUDIT =====")
    target_columns = {"home_win"}
    current_game_columns = {
        "home_points",
        "away_points",
        "home_rebounds",
        "away_rebounds",
        "home_turnovers",
        "away_turnovers",
    }
    feature_set = set(feature_cols)
    forbidden_features = sorted((target_columns | current_game_columns).intersection(feature_set))

    feature_nulls = int(feature_df[feature_cols].isnull().sum().sum())
    feature_infs = int(np.isinf(feature_df[feature_cols].to_numpy()).sum())
    duplicate_games = int(feature_df.duplicated(subset=["date", "home_team", "away_team"]).sum())
    monotonic_dates = bool(feature_df["date"].is_monotonic_increasing)
    trainable_rows = len(feature_df)

    prior_home_counts = feature_df.groupby("home_team").cumcount()
    prior_away_counts = feature_df.groupby("away_team").cumcount()
    insufficient_prior_rows = int(((prior_home_counts < 5) | (prior_away_counts < 5)).sum())

    print(f"Trainable feature rows: {trainable_rows}")
    advanced_count = len([column for column in feature_cols if column in ADVANCED_FEATURE_COLS])

    print(f"Feature columns: {len(feature_cols)}")
    print(f"Advanced boxscore feature columns enabled: {advanced_count}")
    print(f"Feature nulls: {feature_nulls}")
    print(f"Feature infinities: {feature_infs}")
    print(f"Duplicate feature games: {duplicate_games}")
    print(f"Dates monotonic increasing: {monotonic_dates}")
    print(f"Forbidden target/current-game features included: {forbidden_features}")
    print(
        "First retained rows per team after rolling-window drop "
        f"(informational, not a leakage failure): {insufficient_prior_rows}"
    )
    print("Feature seasons:")
    print(feature_df["season"].value_counts().sort_index().to_string())

    issue_count = (
        feature_nulls
        + feature_infs
        + duplicate_games
        + len(forbidden_features)
        + (0 if monotonic_dates else 1)
    )
    print(f"Leakage audit status: {'PASS' if issue_count == 0 else 'WARN'}")


# =====================================================
# FEATURE ENGINEERING
# =====================================================


# Function: add_target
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


# Function: safe_divide
def safe_divide(numerator, denominator):
    numerator = pd.to_numeric(numerator, errors="coerce")
    denominator = pd.to_numeric(denominator, errors="coerce")
    return numerator.div(denominator.replace(0, np.nan))


# Function: has_boxscore_advanced_stats
def has_boxscore_advanced_stats(df):
    available_columns = [column for column in OPTIONAL_NUMERIC_COLUMNS if column in df.columns]
    if len(available_columns) != len(OPTIONAL_NUMERIC_COLUMNS):
        return False

    return bool(df[available_columns].notna().any(axis=1).any())


# Function: add_game_advanced_stats
def add_game_advanced_stats(df):
    df = df.copy()

    for column in OPTIONAL_NUMERIC_COLUMNS:
        if column not in df.columns:
            df[column] = np.nan
        df[column] = pd.to_numeric(df[column], errors="coerce")

    for side, opponent in (("home", "away"), ("away", "home")):
        points = df[f"{side}_points"]
        opp_points = df[f"{opponent}_points"]
        fga = df[f"{side}_field_goals_attempted"]
        opp_fga = df[f"{opponent}_field_goals_attempted"]
        fgm = df[f"{side}_field_goals_made"]
        three_pm = df[f"{side}_three_pointers_made"]
        fta = df[f"{side}_free_throws_attempted"]
        opp_fta = df[f"{opponent}_free_throws_attempted"]
        oreb = df[f"{side}_rebounds_offensive"]
        opp_oreb = df[f"{opponent}_rebounds_offensive"]
        dreb = df[f"{side}_rebounds_defensive"]
        opp_dreb = df[f"{opponent}_rebounds_defensive"]
        assists = df[f"{side}_assists"]
        turnovers = df[f"{side}_turnovers"]
        opp_turnovers = df[f"{opponent}_turnovers"]

        possessions = fga + (0.44 * fta) - oreb + turnovers
        opp_possessions = opp_fga + (0.44 * opp_fta) - opp_oreb + opp_turnovers

        df[f"{side}_off_rating"] = safe_divide(points * 100, possessions)
        df[f"{side}_def_rating"] = safe_divide(opp_points * 100, opp_possessions)
        df[f"{side}_net_rating"] = df[f"{side}_off_rating"] - df[f"{side}_def_rating"]
        df[f"{side}_pace"] = (possessions + opp_possessions) / 2
        df[f"{side}_efg_pct"] = safe_divide(fgm + (0.5 * three_pm), fga)
        df[f"{side}_ts_pct"] = safe_divide(points, 2 * (fga + (0.44 * fta)))
        df[f"{side}_oreb_pct"] = safe_divide(oreb, oreb + opp_dreb)
        df[f"{side}_dreb_pct"] = safe_divide(dreb, dreb + opp_oreb)
        df[f"{side}_ast_ratio"] = safe_divide(assists * 100, possessions)
        df[f"{side}_tov_pct"] = safe_divide(turnovers, possessions)

    return df



# Function: prior_rolling_mean
def prior_rolling_mean(series, window, min_periods=None):
    return series.shift(1).rolling(window, min_periods=min_periods or window).mean()


# Function: prior_rolling_std
def prior_rolling_std(series, window, min_periods=5):
    return series.shift(1).rolling(window, min_periods=min_periods).std()


# Function: build_team_game_history
def build_team_game_history(df):
    rows = []
    for game_index, row in df.iterrows():
        for side, opponent, is_home in (("home", "away", 1), ("away", "home", 0)):
            minutes = row.get(f"{side}_minutes", np.nan)
            rows.append({
                "game_index": game_index,
                "date": row["date"],
                "team": row[f"{side}_team"],
                "opponent": row[f"{opponent}_team"],
                "current_site": row["home_team"],
                "is_home": is_home,
                "points_for": row[f"{side}_points"],
                "points_against": row[f"{opponent}_points"],
                "rebounds": row[f"{side}_rebounds"],
                "turnovers": row[f"{side}_turnovers"],
                "win": int(row[f"{side}_points"] > row[f"{opponent}_points"]),
                "margin": row[f"{side}_points"] - row[f"{opponent}_points"],
                "team_elo": row[f"{side}_elo"],
                "opponent_elo": row[f"{opponent}_elo"],
                "opponent_def_rating": row.get(f"{opponent}_def_rating", np.nan),
                "strength_adjusted_margin": (
                    row[f"{side}_points"] - row[f"{opponent}_points"]
                    + ((row[f"{opponent}_elo"] - 1500) / 25)
                ),
                "is_overtime": int(pd.notna(minutes) and float(minutes) > 240),
                **{
                    metric: row.get(f"{side}_{metric}", np.nan)
                    for metric in ADVANCED_METRIC_NAMES
                },
            })

    return pd.DataFrame(rows).sort_values(["team", "date", "game_index"]).reset_index(drop=True)


# Function: add_schedule_context_to_team_history
def add_schedule_context_to_team_history(team_games):
    context_rows = []

    for _, team_df in team_games.groupby("team", sort=False):
        previous_dates = []
        previous_site = None
        previous_overtime = 0
        previous_is_home = None
        home_stand_length = 0
        road_trip_length = 0

        for row in team_df.itertuples(index=False):
            game_date = row.date
            current_site = row.current_site
            current_is_home = int(row.is_home)

            if previous_dates:
                rest_days = max(int((game_date - previous_dates[-1]).days), 0)
            else:
                rest_days = 5

            games_in_last_4_days = sum(
                0 <= (game_date - previous_date).days <= 3
                for previous_date in previous_dates
            )
            games_in_last_6_days = sum(
                0 <= (game_date - previous_date).days <= 5
                for previous_date in previous_dates
            )

            if previous_site is None:
                travel_miles = 0.0
                timezone_change = 0.0
                altitude_change = 0.0
            else:
                travel_miles = haversine_miles(previous_site, current_site)
                timezone_change = abs(
                    team_market_info(current_site)["tz"]
                    - team_market_info(previous_site)["tz"]
                )
                altitude_change = abs(
                    team_market_info(current_site)["altitude_ft"]
                    - team_market_info(previous_site)["altitude_ft"]
                )

            if current_is_home:
                home_stand_length = home_stand_length + 1 if previous_is_home == 1 else 1
                road_trip_length = 0
            else:
                road_trip_length = road_trip_length + 1 if previous_is_home == 0 else 1
                home_stand_length = 0

            context_rows.append({
                "game_index": row.game_index,
                "team": row.team,
                "rest_days": rest_days,
                "games_3in4": int(games_in_last_4_days >= 2),
                "games_4in6": int(games_in_last_6_days >= 3),
                "prev_game_overtime": int(previous_overtime),
                "home_stand_length": home_stand_length if current_is_home else 0,
                "road_trip_length": road_trip_length if not current_is_home else 0,
                "consecutive_road_games": road_trip_length if not current_is_home else 0,
                "travel_miles": travel_miles,
                "timezone_change": timezone_change,
                "altitude_change_ft": altitude_change,
            })

            previous_dates.append(game_date)
            previous_site = current_site
            previous_overtime = row.is_overtime
            previous_is_home = current_is_home

    return team_games.merge(pd.DataFrame(context_rows), on=["game_index", "team"], how="left")


# Function: add_rolling_features
def add_rolling_features(df, window=5):
    """
    Rolling features are built from each team's complete prior game history.
    The current game's boxscore never enters its own feature row.
    """

    df = df.copy().reset_index(drop=True)
    team_games = build_team_game_history(df)
    team_games = add_schedule_context_to_team_history(team_games)

    grouped = team_games.groupby("team", group_keys=False)
    rolling_specs = {
        "points_for": "points",
        "points_against": "allowed",
        "rebounds": "rebounds",
        "turnovers": "turnovers",
        "margin": "margin",
        "opponent_elo": "opponent_elo",
        "strength_adjusted_margin": "strength_adjusted_margin",
    }
    for source_col, feature_name in rolling_specs.items():
        team_games[f"{feature_name}_last{window}"] = grouped[source_col].transform(
            lambda x: prior_rolling_mean(x, window)
        )

    team_games["win_pct_last10"] = grouped["win"].transform(
        lambda x: prior_rolling_mean(x, 10)
    )
    team_games["points_std_last10"] = grouped["points_for"].transform(
        lambda x: prior_rolling_std(x, 10)
    )
    team_games["margin_std_last10"] = grouped["margin"].transform(
        lambda x: prior_rolling_std(x, 10)
    )

    venue_grouped = team_games.groupby(["team", "is_home"], group_keys=False)
    team_games[f"venue_points_last{window}"] = venue_grouped["points_for"].transform(
        lambda x: prior_rolling_mean(x, window)
    )
    team_games[f"venue_allowed_last{window}"] = venue_grouped["points_against"].transform(
        lambda x: prior_rolling_mean(x, window)
    )
    team_games[f"venue_margin_last{window}"] = venue_grouped["margin"].transform(
        lambda x: prior_rolling_mean(x, window)
    )

    if has_boxscore_advanced_stats(df):
        for metric in ADVANCED_METRIC_NAMES:
            team_games[f"{metric}_last{window}"] = grouped[metric].transform(
                lambda x: prior_rolling_mean(x, window)
            )

        team_games[f"opponent_def_rating_last{window}"] = grouped["opponent_def_rating"].transform(
            lambda x: prior_rolling_mean(x, window)
        )
        team_games["net_rating_std_last10"] = grouped["net_rating"].transform(
            lambda x: prior_rolling_std(x, 10)
        )

    team_feature_cols = [
        f"{name}_last{window}" for name in rolling_specs.values()
    ] + [
        "win_pct_last10",
        "points_std_last10",
        "margin_std_last10",
        "rest_days",
        "games_3in4",
        "games_4in6",
        "prev_game_overtime",
        "home_stand_length",
        "road_trip_length",
        "consecutive_road_games",
        "travel_miles",
        "timezone_change",
        "altitude_change_ft",
        f"venue_points_last{window}",
        f"venue_allowed_last{window}",
        f"venue_margin_last{window}",
    ]

    if has_boxscore_advanced_stats(df):
        team_feature_cols.extend(
            [f"{metric}_last{window}" for metric in ADVANCED_METRIC_NAMES]
            + [f"opponent_def_rating_last{window}", "net_rating_std_last10"]
        )

    home_features = (
        team_games[team_games["is_home"] == 1]
        .set_index("game_index")[team_feature_cols]
        .add_prefix("home_")
    )
    away_features = (
        team_games[team_games["is_home"] == 0]
        .set_index("game_index")[team_feature_cols]
        .add_prefix("away_")
    )

    df = df.join(home_features, how="left")
    df = df.join(away_features, how="left")

    df["home_home_points_last5"] = df["home_venue_points_last5"]
    df["away_away_points_last5"] = df["away_venue_points_last5"]
    df["home_home_allowed_last5"] = df["home_venue_allowed_last5"]
    df["away_away_allowed_last5"] = df["away_venue_allowed_last5"]
    df["home_home_point_diff_last5"] = df["home_venue_margin_last5"]
    df["away_away_point_diff_last5"] = df["away_venue_margin_last5"]

    df["game_altitude_ft"] = df["home_team"].map(
        lambda team: team_market_info(team)["altitude_ft"]
    )

    return df



# Function: add_winrate_features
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



# Function: add_rest_days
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


# Function: add_matchup_features
def add_matchup_features(df):
    df["home_point_diff_last5"] = df["home_points_last5"] - df["home_allowed_last5"]
    df["away_point_diff_last5"] = df["away_points_last5"] - df["away_allowed_last5"]
    df["point_diff_gap"] = df["home_point_diff_last5"] - df["away_point_diff_last5"]
    df["venue_point_diff_gap"] = df["home_home_point_diff_last5"] - df["away_away_point_diff_last5"]
    df["rebound_diff_last5"] = df["home_rebounds_last5"] - df["away_rebounds_last5"]
    df["turnover_diff_last5"] = df["home_turnovers_last5"] - df["away_turnovers_last5"]
    df["win_pct_diff_last10"] = df["home_win_pct_last10"] - df["away_win_pct_last10"]
    df["rest_diff"] = df["home_rest_days"] - df["away_rest_days"]
    df["home_is_back_to_back"] = (df["home_rest_days"] <= 1).astype(int)
    df["away_is_back_to_back"] = (df["away_rest_days"] <= 1).astype(int)
    df["elo_diff"] = df["home_elo"] - df["away_elo"]
    df["travel_miles_diff"] = df["home_travel_miles"] - df["away_travel_miles"]
    df["timezone_change_diff"] = df["home_timezone_change"] - df["away_timezone_change"]
    df["altitude_change_diff"] = df["home_altitude_change_ft"] - df["away_altitude_change_ft"]
    df["margin_diff_last5"] = df["home_margin_last5"] - df["away_margin_last5"]
    df["opponent_elo_diff_last5"] = df["home_opponent_elo_last5"] - df["away_opponent_elo_last5"]
    df["strength_adjusted_margin_diff_last5"] = (
        df["home_strength_adjusted_margin_last5"]
        - df["away_strength_adjusted_margin_last5"]
    )
    df["points_consistency_diff"] = df["away_points_std_last10"] - df["home_points_std_last10"]
    df["margin_consistency_diff"] = df["away_margin_std_last10"] - df["home_margin_std_last10"]

    for metric in ADVANCED_METRIC_NAMES:
        home_col = f"home_{metric}_last5"
        away_col = f"away_{metric}_last5"
        if home_col in df.columns and away_col in df.columns:
            df[f"{metric}_diff_last5"] = df[home_col] - df[away_col]

    if "home_opponent_def_rating_last5" in df.columns and "away_opponent_def_rating_last5" in df.columns:
        df["opponent_def_rating_diff_last5"] = (
            df["home_opponent_def_rating_last5"] - df["away_opponent_def_rating_last5"]
        )

    if "home_net_rating_std_last10" in df.columns and "away_net_rating_std_last10" in df.columns:
        df["net_rating_consistency_diff"] = (
            df["away_net_rating_std_last10"] - df["home_net_rating_std_last10"]
        )

    return df


# Function: add_season_timing_features
def add_season_timing_features(df):
    df = df.copy()
    seasons = df["date"].map(nba_season_label)
    season_positions = df.groupby(seasons).cumcount()
    season_lengths = df.groupby(seasons)["date"].transform("count").sub(1).replace(0, 1)

    df["season_month"] = df["date"].dt.month
    df["season_progress"] = season_positions / season_lengths
    df["is_late_season"] = (df["season_progress"] >= 0.70).astype(int)
    df["is_post_all_star"] = (
        (df["date"].dt.month > 2)
        | ((df["date"].dt.month == 2) & (df["date"].dt.day >= 15))
    ).astype(int)
    return df


# =====================================================
# SIMPLE ELO SYSTEM
# =====================================================


# Function: add_elo_ratings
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


# Function: calculate_latest_elo_ratings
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


# Function: build_feature_dataset
def build_feature_dataset(df, feature_cols=None):
    original_rows = len(df)

    df = clean_nba_games(df)
    df = add_target(df)
    df = add_game_advanced_stats(df)
    df = add_elo_ratings(df)
    df = add_rolling_features(df)
    df = add_matchup_features(df)
    df = add_season_timing_features(df)

    active_feature_cols = feature_cols or select_feature_cols(df)
    df = df.dropna(subset=active_feature_cols + ["home_win"]).reset_index(drop=True)

    if df.empty:
        raise ValueError(
            "Feature engineering produced 0 trainable rows. "
            f"Started with {original_rows} rows, but rolling features need enough "
            "prior games for each team. Add more historical rows to nba_games.csv "
            "or reduce the rolling windows."
        )

    df["season"] = df["date"].map(nba_season_label)
    return df


# Function: transform_nba_training_data
def transform_nba_training_data(df):
    dataset = build_feature_dataset(df)
    feature_cols = select_feature_cols(dataset)
    X = dataset[feature_cols]
    y = dataset["home_win"]
    return X, y, feature_cols


# Function: transform_nba_prediction_features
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

    placeholder = {column: np.nan for column in df.columns}
    placeholder.update({
        "date": df["date"].max() + pd.Timedelta(days=1),
        "home_team": home,
        "away_team": away,
        "home_points": 1,
        "away_points": 0,
        "home_rebounds": 1,
        "away_rebounds": 1,
        "home_turnovers": 1,
        "away_turnovers": 1,
    })

    prediction_df = pd.concat([df, pd.DataFrame([placeholder])], ignore_index=True)
    feature_df = build_feature_dataset(prediction_df, feature_cols=feature_cols)
    matchup_rows = feature_df[
        (feature_df["date"] == placeholder["date"])
        & (feature_df["home_team"] == home)
        & (feature_df["away_team"] == away)
    ]
    if matchup_rows.empty:
        raise ValueError(
            "Not enough recent all-game and venue-split NBA history for these teams. "
            "Refresh with more games before predicting."
        )

    feature_row = matchup_rows.iloc[[-1]]
    missing_feature_values = [
        column for column in feature_cols
        if column not in feature_row.columns or pd.isna(feature_row.iloc[0][column])
    ]
    if missing_feature_values:
        raise ValueError(
            "Prediction data is missing values for trained NBA feature(s): "
            + ", ".join(missing_feature_values)
            + ". Refresh NBA data so the saved boxscore stats match the model schema."
        )

    return feature_row[feature_cols]


prepare_dataset = transform_nba_training_data


# Function: split_train_validation_test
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


# Function: split_time_holdout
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
# FEATURE SELECTION
# =====================================================


# Function: build_feature_selection_model
def build_feature_selection_model(random_state=42):
    return XGBClassifier(
        objective="binary:logistic",
        eval_metric="logloss",
        n_estimators=140,
        learning_rate=0.035,
        max_depth=2,
        min_child_weight=6,
        subsample=0.85,
        colsample_bytree=0.75,
        gamma=0.1,
        reg_alpha=0.3,
        reg_lambda=6,
        random_state=random_state,
        n_jobs=-1,
        use_label_encoder=False,
    )


# Function: rank_features_by_backtest_importance
def rank_features_by_backtest_importance(X, y, n_splits=4):
    n_splits = min(n_splits, len(X) - 1)
    if n_splits < 2:
        return pd.Series(1.0, index=X.columns)

    tscv = TimeSeriesSplit(n_splits=n_splits)
    importances = pd.Series(0.0, index=X.columns)
    fitted_folds = 0

    for fold_index, (train_idx, val_idx) in enumerate(tscv.split(X), start=1):
        if y.iloc[train_idx].nunique() < 2 or y.iloc[val_idx].nunique() < 2:
            continue

        model = build_feature_selection_model(random_state=41 + fold_index)
        model.fit(X.iloc[train_idx], y.iloc[train_idx])

        fold_importances = pd.Series(model.feature_importances_, index=X.columns)
        if fold_importances.sum() > 0:
            fold_importances = fold_importances / fold_importances.sum()

        importances = importances.add(fold_importances, fill_value=0.0)
        fitted_folds += 1

    if fitted_folds == 0 or importances.sum() == 0:
        return pd.Series(1.0, index=X.columns)

    return (importances / fitted_folds).sort_values(ascending=False)


# Function: feature_candidate_sizes
def feature_candidate_sizes(total_features):
    sizes = [
        size for size in FEATURE_SELECTION_CANDIDATE_SIZES
        if size < total_features
    ]
    sizes.append(total_features)
    return sorted(set(sizes))


# Function: selected_columns_for_size
def selected_columns_for_size(ranked_features, size, required_cols=None):
    required_cols = [
        column for column in (required_cols or [])
        if column in ranked_features
    ]
    selected = list(required_cols)

    for column in ranked_features:
        if column in selected:
            continue
        selected.append(column)
        if len(selected) >= size:
            break

    return selected


# Function: select_features_by_validation
def select_features_by_validation(X_train, y_train, X_val, y_val, required_cols=None):
    required_cols = required_cols or FEATURE_SELECTION_REQUIRED_COLS
    print("\n===== FEATURE SELECTION =====")
    print(f"Candidate feature columns before selection: {X_train.shape[1]}")

    importance = rank_features_by_backtest_importance(X_train, y_train)
    ranked_features = importance.index.tolist()
    for column in required_cols:
        if column in X_train.columns and column not in ranked_features:
            ranked_features.append(column)

    print("Top validation/backtest importance features:")
    top_features = importance.head(20).reset_index()
    top_features.columns = ["feature", "importance"]
    print(top_features.to_string(index=False, formatters={"importance": "{:.5f}".format}))

    results = []
    best_model = None
    for size in feature_candidate_sizes(len(ranked_features)):
        selected_cols = selected_columns_for_size(ranked_features, size, required_cols)
        model = build_feature_selection_model()
        model.fit(X_train[selected_cols], y_train)
        probs = model.predict_proba(X_val[selected_cols])[:, 1]
        preds = (probs >= 0.5).astype(int)
        metrics = prediction_metrics(y_val, preds, probs)

        results.append({
            "feature_count": len(selected_cols),
            "accuracy": metrics["accuracy"],
            "roc_auc": metrics["roc_auc"],
            "log_loss": metrics["log_loss"],
            "brier": metrics["brier"],
            "ece": metrics["ece"],
            "features": selected_cols,
        })

        if best_model is None or metrics["log_loss"] < best_model["log_loss"]:
            best_model = results[-1]

    results_df = pd.DataFrame(results)
    print("\nFeature-count validation comparison:")
    print(results_df.drop(columns=["features"]).to_string(index=False, formatters={
        "accuracy": "{:.4f}".format,
        "roc_auc": "{:.4f}".format,
        "log_loss": "{:.4f}".format,
        "brier": "{:.4f}".format,
        "ece": "{:.4f}".format,
    }))

    eligible = results_df[
        results_df["log_loss"] <= best_model["log_loss"] + FEATURE_SELECTION_LOGLOSS_TOLERANCE
    ].sort_values(["feature_count", "log_loss"])
    selected = eligible.iloc[0].to_dict()
    selected_cols = selected["features"]

    print(
        f"\nSelected {len(selected_cols)} feature(s): "
        f"validation log loss {selected['log_loss']:.4f}, "
        f"best log loss {best_model['log_loss']:.4f}."
    )
    print("Selected features:")
    print(pd.Series(selected_cols).to_string(index=False))

    return selected_cols, results_df


# =====================================================
# TRAIN MODEL
# =====================================================


# Function: train_model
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
            "max_depth": [2, 3, 4, 5],
            "subsample": [0.7, 0.85, 1.0],
            "colsample_bytree": [0.6, 0.8, 1.0],
            "min_child_weight": [3, 5, 8],
            "gamma": [0, 0.1, 0.3],
            "reg_alpha": [0, 0.2, 0.5, 1],
            "reg_lambda": [2, 5, 8]
        }
        n_iter = 20
        n_splits = min(5, len(X) - 1)
    else:
        param_grid = {
            "n_estimators": [75, 125],
            "learning_rate": [0.03, 0.07],
            "max_depth": [2, 3, 4],
            "subsample": [0.8, 1.0],
            "colsample_bytree": [0.6, 0.8],
            "min_child_weight": [3, 5],
            "gamma": [0, 0.1],
            "reg_alpha": [0.2, 0.5],
            "reg_lambda": [2, 5]
        }
        n_iter = 6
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


# Function: calibration_summary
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


# Function: prediction_metrics
def prediction_metrics(y, preds, probs):
    metrics = {
        "accuracy": accuracy_score(y, preds),
        "log_loss": log_loss(y, probs),
        "brier": brier_score_loss(y, probs),
    }
    metrics["roc_auc"] = roc_auc_score(y, probs) if y.nunique() > 1 else float("nan")
    _, metrics["ece"] = calibration_summary(y, probs)
    return metrics


# Function: print_metrics
def print_metrics(label, metrics):
    print(f"{label:<18} Accuracy: {metrics['accuracy']:.4f}  "
          f"ROC-AUC: {metrics['roc_auc']:.4f}  "
          f"LogLoss: {metrics['log_loss']:.4f}  "
          f"Brier: {metrics['brier']:.4f}  "
          f"ECE: {metrics['ece']:.4f}")


# Function: print_confusion_matrix
def print_confusion_matrix(y, preds, label="Confusion matrix"):
    matrix = confusion_matrix(y, preds, labels=[0, 1])
    matrix_df = pd.DataFrame(
        matrix,
        index=["actual_away_win", "actual_home_win"],
        columns=["pred_away_win", "pred_home_win"],
    )
    tn, fp, fn, tp = matrix.ravel()

    away_recall = tn / (tn + fp) if (tn + fp) else float("nan")
    home_recall = tp / (tp + fn) if (tp + fn) else float("nan")

    print(f"\n{label} (target: 1 = home win, 0 = away win):")
    print(matrix_df.to_string())
    print(
        f"Away-win recall: {away_recall:.3f} | "
        f"Home-win recall: {home_recall:.3f}"
    )


# Function: confidence_filtered_summary
def confidence_filtered_summary(y, probs, thresholds=None):
    thresholds = thresholds or [0.50, 0.55, 0.60, 0.65, 0.70, 0.75]
    y_values = y.to_numpy() if hasattr(y, "to_numpy") else np.asarray(y)
    probs = np.asarray(probs)
    confidence = np.maximum(probs, 1 - probs)
    preds = (probs >= 0.5).astype(int)

    rows = []
    for threshold in thresholds:
        mask = confidence >= threshold
        picked = int(mask.sum())
        if picked:
            accuracy = float(accuracy_score(y_values[mask], preds[mask]))
            avg_confidence = float(confidence[mask].mean())
        else:
            accuracy = float("nan")
            avg_confidence = float("nan")

        rows.append({
            "threshold": threshold,
            "picks": picked,
            "coverage": picked / len(y_values) if len(y_values) else 0.0,
            "accuracy": accuracy,
            "avg_confidence": avg_confidence,
        })

    return pd.DataFrame(rows)


# Function: print_confidence_filtered_evaluation
def print_confidence_filtered_evaluation(y, probs, label="Confidence-filtered picks"):
    summary = confidence_filtered_summary(y, probs)
    print(f"\n{label}:")
    print(summary.to_string(index=False, formatters={
        "threshold": "{:.2f}".format,
        "coverage": "{:.1%}".format,
        "accuracy": lambda value: "n/a" if pd.isna(value) else f"{value:.4f}",
        "avg_confidence": lambda value: "n/a" if pd.isna(value) else f"{value:.4f}",
    }))

    qualifying = summary[(summary["picks"] > 0) & (summary["accuracy"] >= 0.75)]
    if qualifying.empty:
        best = summary.loc[summary["accuracy"].idxmax()]
        print(
            "No threshold reached 75% accuracy on this split. "
            f"Best shown threshold was {best['threshold']:.2f} with "
            f"{best['accuracy']:.4f} accuracy on {int(best['picks'])} pick(s)."
        )
    else:
        first = qualifying.iloc[0]
        print(
            f"First threshold reaching 75% accuracy: {first['threshold']:.2f} "
            f"with {first['accuracy']:.4f} accuracy on {int(first['picks'])} pick(s) "
            f"({first['coverage']:.1%} coverage)."
        )


# Function: evaluate_model
def evaluate_model(model, X, y, plot_roc=False):
    preds = model.predict(X)
    probs = model.predict_proba(X)[:, 1]
    metrics = prediction_metrics(y, preds, probs)

    print("\n===== MODEL PERFORMANCE =====")
    print_metrics("Model", metrics)
    print_confusion_matrix(y, preds)
    print_confidence_filtered_evaluation(y, probs)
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


# Function: evaluate_split
def evaluate_split(model, X, y, label):
    print(f"\n===== {label} =====")
    print(f"Rows: {len(X)}")
    evaluate_model(model, X, y)


# Function: evaluate_time_holdout
def evaluate_time_holdout(best_model, X_train, X_test, y_train, y_test, refit=True):
    holdout_model = clone(best_model) if refit else best_model
    if refit:
        holdout_model.fit(X_train, y_train)

    print("\n===== TIME HOLDOUT PERFORMANCE =====")
    print(f"Train rows: {len(X_train)}")
    print(f"Test rows : {len(X_test)}")
    evaluate_model(holdout_model, X_test, y_test)

    return holdout_model


# Function: evaluate_baselines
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


# Function: evaluate_season_backtests
def evaluate_season_backtests(model_template, feature_df, feature_cols=None):
    feature_cols = feature_cols or select_feature_cols(feature_df)
    seasons = sorted(feature_df["season"].unique())
    results = []

    print("\n===== SEASON BACKTESTS =====")
    for season in seasons[1:]:
        train_df = feature_df[feature_df["season"] < season]
        test_df = feature_df[feature_df["season"] == season]

        if len(train_df) < 20 or len(test_df) < 10 or train_df["home_win"].nunique() < 2:
            continue

        model = clone(model_template)
        X_train = train_df[feature_cols]
        y_train = train_df["home_win"]
        X_test = test_df[feature_cols]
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


# Function: save_model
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


# Function: parse_args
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
    parser.add_argument(
        "--fetch-workers",
        type=int,
        default=8,
        help="Parallel workers for NBA CDN/S3 boxscore fetching.",
    )
    parser.add_argument(
        "--no-boxscore-cache",
        action="store_true",
        help="Disable local JSON boxscore cache while fetching NBA CDN/S3 data.",
    )
    return parser.parse_args()


# Function: main
def main():
    args = parse_args()

    print("Loading data...")
    df = load_data(
        refresh_data=args.refresh_data,
        seasons=args.seasons,
        include_today=not args.skip_today,
        max_games=args.max_games,
        fetch_source=args.fetch_source,
        fetch_workers=max(args.fetch_workers, 1),
        use_boxscore_cache=not args.no_boxscore_cache,
    )
    if DATA_PATH.exists():
        raw_df = pd.read_csv(DATA_PATH)
        audit_nba_data(raw_df, "raw NBA CSV on disk")
    audit_nba_data(df, "cleaned NBA data")
    if DATA_PATH.exists():
        raw_dates = pd.to_datetime(raw_df["date"], errors="coerce")
        if len(raw_df) != len(df) or raw_dates.min() != df["date"].min() or raw_dates.max() != df["date"].max():
            print(
                "\nNOTE: raw nba_games.csv differs from the cleaned training data. "
                "Training uses backend/data/cleaned/nba_games_clean.csv."
            )

    print("Engineering features...")
    feature_df = build_feature_dataset(df)
    feature_cols = select_feature_cols(feature_df)
    audit_feature_dataset(feature_df, feature_cols)
    X = feature_df[feature_cols]
    y = feature_df["home_win"]
    X_train, X_val, X_test, y_train, y_val, y_test = split_train_validation_test(X, y)
    print(
        "Time split rows | "
        f"train: {len(X_train)} ({len(X_train) / len(X):.1%}) | "
        f"validation: {len(X_val)} ({len(X_val) / len(X):.1%}) | "
        f"test: {len(X_test)} ({len(X_test) / len(X):.1%})"
    )
    feature_cols, _ = select_features_by_validation(X_train, y_train, X_val, y_val)
    X = X[feature_cols]
    X_train = X_train[feature_cols]
    X_val = X_val[feature_cols]
    X_test = X_test[feature_cols]

    print("Training model...")
    model = train_model(X_train, y_train, full_search=args.full_search)

    print("Evaluating...")
    evaluate_split(model, X_val, y_val, "VALIDATION PERFORMANCE")
    evaluate_baselines(X_train, X_val, y_train, y_val)
    evaluate_split(model, X_test, y_test, "FINAL TEST PERFORMANCE")
    evaluate_baselines(pd.concat([X_train, X_val]), X_test, pd.concat([y_train, y_val]), y_test)
    evaluate_season_backtests(model, feature_df, feature_cols)

    print("Saving model...")
    final_model = clone(model)
    final_model.fit(pd.concat([X_train, X_val]), pd.concat([y_train, y_val]))
    save_model(final_model, feature_cols)

    print("\nDone.")


if __name__ == "__main__":
    main()
