import argparse
import json
import time
from datetime import datetime
from pathlib import Path

import joblib
import pandas as pd
import requests
from requests import RequestException
from sklearn.base import clone
from sklearn.metrics import accuracy_score, log_loss, roc_auc_score
from sklearn.model_selection import RandomizedSearchCV, TimeSeriesSplit
from xgboost import XGBClassifier


API_KEY = "18xr/T9OWtLMkGlVOnRSFLJQW61ouS3RiCvOjSZA0EQ/dRtSDzkxvMvHys+CGBb4"
GAMES_URL = "https://api.collegefootballdata.com/games"

BACKEND_DIR = Path(__file__).resolve().parents[2]
MODEL_DIR = BACKEND_DIR / "college_football_model"
MODEL_DIR.mkdir(exist_ok=True)

DATA_DIR = BACKEND_DIR / "data"
JSON_PATH = DATA_DIR / "college_football_games.json"
DATA_PATH = DATA_DIR / "college_football_games.csv"

DEFAULT_START_YEAR = 2024
DEFAULT_END_YEAR = datetime.now().year

REQUIRED_RAW_COLUMNS = [
    "startDate",
    "homeTeam",
    "awayTeam",
    "homePoints",
    "awayPoints",
]

FEATURE_COLS = [
    "home_points_last5",
    "away_points_last5",
    "home_allowed_last5",
    "away_allowed_last5",
    "home_win_pct_last10",
    "away_win_pct_last10",
    "home_rest_days",
    "away_rest_days",
    "home_elo",
    "away_elo",
    "neutral_site",
    "conference_game",
]


def fetch_games_for_year(year, timeout=30, retries=3, pause_seconds=1.0):
    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Accept": "application/json",
    }
    params = {"year": year}

    for attempt in range(1, retries + 1):
        try:
            response = requests.get(
                GAMES_URL,
                headers=headers,
                params=params,
                timeout=timeout,
            )
            response.raise_for_status()
            return response.json()
        except RequestException:
            if attempt == retries:
                raise
            time.sleep(pause_seconds * attempt)


def fetch_all_games(
    start_year=DEFAULT_START_YEAR,
    end_year=None,
    timeout=30,
    retries=3,
):
    if end_year is None:
        end_year = datetime.now().year

    all_games = []
    for year in range(start_year, end_year + 1):
        games = fetch_games_for_year(year, timeout=timeout, retries=retries)
        all_games.extend(games)
        print(f"{year}: fetched {len(games)} game(s)")

    return all_games


def save_games(games):
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    with JSON_PATH.open("w", encoding="utf-8") as json_file:
        json.dump(games, json_file, indent=2)

    pd.DataFrame(games).to_csv(DATA_PATH, index=False)

    print(f"Saved {len(games)} total game(s) to {JSON_PATH}")
    print(f"Saved {len(games)} total game(s) to {DATA_PATH}")


def _bool_series(series):
    return series.fillna(False).astype(bool).astype(int)


def normalize_game_dataframe(df):
    missing_cols = sorted(set(REQUIRED_RAW_COLUMNS) - set(df.columns))
    if missing_cols:
        raise ValueError(
            "college_football_games.csv is missing required columns: "
            + ", ".join(missing_cols)
        )

    games = pd.DataFrame(
        {
            "date": pd.to_datetime(df["startDate"], errors="coerce"),
            "season": pd.to_numeric(df.get("season"), errors="coerce"),
            "week": pd.to_numeric(df.get("week"), errors="coerce"),
            "season_type": df.get("seasonType", "regular"),
            "home_team": df["homeTeam"].astype(str).str.strip(),
            "away_team": df["awayTeam"].astype(str).str.strip(),
            "home_classification": df.get("homeClassification", "").astype(str).str.strip(),
            "away_classification": df.get("awayClassification", "").astype(str).str.strip(),
            "home_conference": df.get("homeConference", "").astype(str).str.strip(),
            "away_conference": df.get("awayConference", "").astype(str).str.strip(),
            "home_points": pd.to_numeric(df["homePoints"], errors="coerce"),
            "away_points": pd.to_numeric(df["awayPoints"], errors="coerce"),
            "neutral_site": _bool_series(df.get("neutralSite", pd.Series(False, index=df.index))),
            "conference_game": _bool_series(
                df.get("conferenceGame", pd.Series(False, index=df.index))
            ),
        }
    )

    games = games.dropna(subset=["date", "home_points", "away_points"])
    games = games[games["home_points"] != games["away_points"]]
    games["home_points"] = games["home_points"].astype(int)
    games["away_points"] = games["away_points"].astype(int)
    games["season"] = games["season"].fillna(games["date"].dt.year).astype(int)
    games["week"] = games["week"].fillna(0).astype(int)

    return games.sort_values(["date", "season", "week"]).reset_index(drop=True)


def load_data(
    refresh_data=False,
    start_year=DEFAULT_START_YEAR,
    end_year=DEFAULT_END_YEAR,
    timeout=30,
    retries=3,
):
    if refresh_data or not DATA_PATH.exists() or DATA_PATH.stat().st_size == 0:
        games = fetch_all_games(
            start_year=start_year,
            end_year=end_year,
            timeout=timeout,
            retries=retries,
        )
        save_games(games)

    raw_df = pd.read_csv(DATA_PATH)
    if raw_df.empty:
        raise ValueError("college_football_games.csv has no game rows.")

    return normalize_game_dataframe(raw_df)


def add_target(df):
    df["home_win"] = (df["home_points"] > df["away_points"]).astype(int)
    return df


def _mean_or_default(values, default):
    return sum(values) / len(values) if values else default


def add_team_history_features(df, k=20, initial_rating=1500):
    df = df.copy()
    league_avg_points = float(
        pd.concat([df["home_points"], df["away_points"]]).mean()
    )
    histories = {}
    ratings = {}
    feature_rows = []

    def state(team):
        histories.setdefault(
            team,
            {"points": [], "allowed": [], "wins": [], "last_date": None},
        )
        ratings.setdefault(team, initial_rating)
        return histories[team]

    for _, row in df.iterrows():
        game_date = row["date"]
        home = row["home_team"]
        away = row["away_team"]
        home_state = state(home)
        away_state = state(away)

        feature_rows.append(
            {
                "home_points_last5": _mean_or_default(
                    home_state["points"][-5:], league_avg_points
                ),
                "away_points_last5": _mean_or_default(
                    away_state["points"][-5:], league_avg_points
                ),
                "home_allowed_last5": _mean_or_default(
                    home_state["allowed"][-5:], league_avg_points
                ),
                "away_allowed_last5": _mean_or_default(
                    away_state["allowed"][-5:], league_avg_points
                ),
                "home_win_pct_last10": _mean_or_default(home_state["wins"][-10:], 0.5),
                "away_win_pct_last10": _mean_or_default(away_state["wins"][-10:], 0.5),
                "home_rest_days": (
                    (game_date - home_state["last_date"]).days
                    if home_state["last_date"] is not None
                    else 7
                ),
                "away_rest_days": (
                    (game_date - away_state["last_date"]).days
                    if away_state["last_date"] is not None
                    else 7
                ),
                "home_elo": ratings[home],
                "away_elo": ratings[away],
                "neutral_site": int(row["neutral_site"]),
                "conference_game": int(row["conference_game"]),
            }
        )

        home_win = int(row["home_points"] > row["away_points"])
        expected_home = 1 / (1 + 10 ** ((ratings[away] - ratings[home]) / 400))
        ratings[home] += k * (home_win - expected_home)
        ratings[away] += k * ((1 - home_win) - (1 - expected_home))

        home_state["points"].append(row["home_points"])
        home_state["allowed"].append(row["away_points"])
        home_state["wins"].append(home_win)
        home_state["last_date"] = game_date

        away_state["points"].append(row["away_points"])
        away_state["allowed"].append(row["home_points"])
        away_state["wins"].append(1 - home_win)
        away_state["last_date"] = game_date

    feature_df = pd.DataFrame(feature_rows, index=df.index)
    for col in FEATURE_COLS:
        df[col] = feature_df[col]

    return df


def prepare_dataset(df):
    original_rows = len(df)

    df = add_target(df)
    df = add_team_history_features(df)
    df = df.dropna(subset=FEATURE_COLS + ["home_win"]).reset_index(drop=True)

    if df.empty:
        raise ValueError(
            "Feature engineering produced 0 trainable rows. "
            f"Started with {original_rows} rows."
        )

    return df[FEATURE_COLS], df["home_win"], FEATURE_COLS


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


def build_latest_features(
    df,
    home_team,
    away_team,
    feature_cols,
    neutral_site=False,
    conference_game=False,
):
    df = add_target(df)
    df = add_team_history_features(df)

    home = home_team.strip()
    away = away_team.strip()
    teams = set(df["home_team"]).union(df["away_team"])
    if home not in teams:
        raise ValueError(f"No game history found for home team: {home_team}")
    if away not in teams:
        raise ValueError(f"No game history found for away team: {away_team}")

    home_rows = df[(df["home_team"] == home) | (df["away_team"] == home)]
    away_rows = df[(df["home_team"] == away) | (df["away_team"] == away)]
    latest_date = df["date"].max()

    def latest_team_values(team, rows):
        scored = []
        allowed = []
        wins = []
        latest_elo = 1500

        for _, row in rows.tail(10).iterrows():
            is_home = row["home_team"] == team
            team_points = row["home_points"] if is_home else row["away_points"]
            opp_points = row["away_points"] if is_home else row["home_points"]
            scored.append(team_points)
            allowed.append(opp_points)
            wins.append(int(team_points > opp_points))
            latest_elo = row["home_elo"] if is_home else row["away_elo"]

        return scored, allowed, wins, latest_elo

    home_scored, home_allowed, home_wins, home_elo = latest_team_values(home, home_rows)
    away_scored, away_allowed, away_wins, away_elo = latest_team_values(away, away_rows)

    features = {
        "home_points_last5": _mean_or_default(home_scored[-5:], df["home_points"].mean()),
        "away_points_last5": _mean_or_default(away_scored[-5:], df["away_points"].mean()),
        "home_allowed_last5": _mean_or_default(home_allowed[-5:], df["away_points"].mean()),
        "away_allowed_last5": _mean_or_default(away_allowed[-5:], df["home_points"].mean()),
        "home_win_pct_last10": _mean_or_default(home_wins[-10:], 0.5),
        "away_win_pct_last10": _mean_or_default(away_wins[-10:], 0.5),
        "home_rest_days": max(int((latest_date - home_rows["date"].max()).days), 0),
        "away_rest_days": max(int((latest_date - away_rows["date"].max()).days), 0),
        "home_elo": home_elo,
        "away_elo": away_elo,
        "neutral_site": int(bool(neutral_site)),
        "conference_game": int(bool(conference_game)),
    }

    return pd.DataFrame([features])[feature_cols]


def build_team_stats(df, team_names, season=None):
    if season is None:
        season = int(df["season"].max())

    season_df = df[df["season"] == season]
    if season_df.empty:
        season_df = df

    summaries = []
    for team in team_names:
        team = team.strip()
        games = season_df[
            (season_df["home_team"] == team) | (season_df["away_team"] == team)
        ].copy()

        if games.empty:
            games = df[(df["home_team"] == team) | (df["away_team"] == team)].copy()

        if games.empty:
            summaries.append({
                "TEAM": team,
                "SEASON": season,
                "GAMES": 0,
                "CLASSIFICATION": None,
                "CONFERENCE": None,
                "RECORD": "0-0",
                "W": 0,
                "L": 0,
                "WIN_PCT": 0.0,
                "PTS": 0.0,
                "OPP_PTS": 0.0,
                "POINT_DIFF": 0.0,
                "HOME_RECORD": "0-0",
                "HOME_WIN_PCT": 0.0,
                "AWAY_RECORD": "0-0",
                "AWAY_WIN_PCT": 0.0,
                "LAST_GAME": None,
            })
            continue

        is_home = games["home_team"] == team
        team_points = games["home_points"].where(is_home, games["away_points"])
        opp_points = games["away_points"].where(is_home, games["home_points"])
        wins = team_points > opp_points
        classifications = games["home_classification"].where(
            is_home,
            games["away_classification"],
        ).replace({"": None, "nan": None}).dropna()
        conferences = games["home_conference"].where(
            is_home,
            games["away_conference"],
        ).replace({"": None, "nan": None}).dropna()

        home_games = games[games["home_team"] == team]
        away_games = games[games["away_team"] == team]
        home_wins = (home_games["home_points"] > home_games["away_points"]).sum()
        away_wins = (away_games["away_points"] > away_games["home_points"]).sum()
        home_count = len(home_games)
        away_count = len(away_games)

        game_count = len(games)
        win_count = int(wins.sum())
        loss_count = int(game_count - win_count)
        home_win_count = int(home_wins)
        away_win_count = int(away_wins)

        summaries.append({
            "TEAM": team,
            "SEASON": int(games["season"].max()),
            "GAMES": int(game_count),
            "CLASSIFICATION": (
                classifications.mode().iloc[0] if not classifications.empty else None
            ),
            "CONFERENCE": conferences.mode().iloc[0] if not conferences.empty else None,
            "RECORD": f"{win_count}-{loss_count}",
            "W": win_count,
            "L": loss_count,
            "WIN_PCT": round(win_count / game_count, 3),
            "PTS": round(float(team_points.mean()), 1),
            "OPP_PTS": round(float(opp_points.mean()), 1),
            "POINT_DIFF": round(float((team_points - opp_points).mean()), 1),
            "HOME_RECORD": f"{home_win_count}-{home_count - home_win_count}",
            "HOME_WIN_PCT": round(home_win_count / home_count, 3) if home_count else 0.0,
            "AWAY_RECORD": f"{away_win_count}-{away_count - away_win_count}",
            "AWAY_WIN_PCT": round(away_win_count / away_count, 3) if away_count else 0.0,
            "LAST_GAME": games["date"].max().strftime("%Y-%m-%d"),
        })

    return summaries


def build_team_rankings(df, team_names, season=None, min_games=5):
    if season is None:
        season = int(df["season"].max())

    season_df = df[df["season"] == season]
    if season_df.empty:
        season_df = df

    all_teams = sorted(set(season_df["home_team"]).union(season_df["away_team"]))
    summaries = build_team_stats(df, all_teams, season=season)
    selected_summaries = build_team_stats(df, team_names, season=season)
    selected_classes = {
        team["CLASSIFICATION"] for team in selected_summaries
        if team.get("CLASSIFICATION")
    }
    rank_pool = [
        team for team in summaries
        if team["GAMES"] >= min_games or team["TEAM"] in team_names
    ]
    if len(selected_classes) == 1:
        selected_class = next(iter(selected_classes))
        rank_pool = [
            team for team in rank_pool
            if team.get("CLASSIFICATION") == selected_class or team["TEAM"] in team_names
        ]

    rank_specs = {
        "overall": (
            lambda team: (team["WIN_PCT"], team["W"], team["POINT_DIFF"]),
            True,
        ),
        "winPct": (lambda team: team["WIN_PCT"], True),
        "offense": (lambda team: team["PTS"], True),
        "defense": (lambda team: team["OPP_PTS"], False),
        "pointDiff": (lambda team: team["POINT_DIFF"], True),
        "home": (lambda team: team["HOME_WIN_PCT"], True),
        "away": (lambda team: team["AWAY_WIN_PCT"], True),
    }

    ranking_maps = {}
    for key, (sort_value, descending) in rank_specs.items():
        sorted_teams = sorted(
            rank_pool,
            key=sort_value,
            reverse=descending,
        )
        ranking_maps[key] = {
            team["TEAM"]: index
            for index, team in enumerate(sorted_teams, start=1)
        }

    return [
        {
            "teamName": team,
            "season": season,
            "rankings": {
                key: ranking_maps[key].get(team)
                for key in rank_specs
            },
        }
        for team in team_names
    ]


def train_model(X, y, full_search=False):
    if len(X) < 6:
        raise ValueError(
            f"Need at least 6 trainable rows for time-series cross-validation; got {len(X)}."
        )

    if y.nunique() < 2:
        raise ValueError(
            "Training target has only one class. Include both home wins and away wins "
            "in college_football_games.csv before training."
        )

    model = XGBClassifier(
        objective="binary:logistic",
        eval_metric="logloss",
        random_state=42,
        n_jobs=1,
    )

    if full_search:
        param_grid = {
            "n_estimators": [200, 300, 500],
            "learning_rate": [0.01, 0.03, 0.05],
            "max_depth": [3, 4, 5],
            "subsample": [0.7, 0.8, 1.0],
            "colsample_bytree": [0.7, 0.8, 1.0],
            "min_child_weight": [1, 3, 5],
        }
        n_iter = 20
        n_splits = min(5, len(X) - 1)
    else:
        param_grid = {
            "n_estimators": [100, 175],
            "learning_rate": [0.03, 0.07],
            "max_depth": [3, 4],
            "subsample": [0.8, 1.0],
            "colsample_bytree": [0.8, 1.0],
            "min_child_weight": [1, 3],
        }
        n_iter = 4
        n_splits = min(3, len(X) - 1)

    search = RandomizedSearchCV(
        estimator=model,
        param_distributions=param_grid,
        n_iter=n_iter,
        scoring="roc_auc",
        cv=TimeSeriesSplit(n_splits=n_splits),
        verbose=2,
        n_jobs=1,
        random_state=42,
    )
    search.fit(X, y)

    print("\nBest Params:")
    print(search.best_params_)

    return search.best_estimator_


def evaluate_model(model, X, y):
    preds = model.predict(X)
    probs = model.predict_proba(X)[:, 1]

    print("\n===== MODEL PERFORMANCE =====")
    print(f"Accuracy: {accuracy_score(y, preds):.4f}")
    print(f"ROC-AUC : {roc_auc_score(y, probs):.4f}")
    print(f"LogLoss : {log_loss(y, probs):.4f}")


def evaluate_time_holdout(best_model, X_train, X_test, y_train, y_test):
    holdout_model = clone(best_model)
    holdout_model.fit(X_train, y_train)

    print("\n===== TIME HOLDOUT PERFORMANCE =====")
    print(f"Train rows: {len(X_train)}")
    print(f"Test rows : {len(X_test)}")
    evaluate_model(holdout_model, X_test, y_test)

    return holdout_model


def save_model(model, feature_cols):
    model_path = MODEL_DIR / "xgb_model.pkl"
    features_path = MODEL_DIR / "feature_cols.pkl"
    schema_path = MODEL_DIR / "schema.json"
    schema = {
        "version": "1.0.0",
        "sport": "college_football",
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


def parse_args():
    parser = argparse.ArgumentParser(
        description="Fetch college football game data, train the prediction model, and save it."
    )
    parser.add_argument(
        "--refresh-data",
        action="store_true",
        help="Fetch fresh game data from CollegeFootballData before training.",
    )
    parser.add_argument("--start-year", type=int, default=DEFAULT_START_YEAR)
    parser.add_argument("--end-year", type=int, default=DEFAULT_END_YEAR)
    parser.add_argument("--timeout", type=int, default=30)
    parser.add_argument("--retries", type=int, default=3)
    parser.add_argument(
        "--full-search",
        action="store_true",
        help="Run the slower, larger hyperparameter search.",
    )
    return parser.parse_args()


def main():
    args = parse_args()

    print("Loading data...")
    df = load_data(
        refresh_data=args.refresh_data,
        start_year=args.start_year,
        end_year=args.end_year,
        timeout=args.timeout,
        retries=args.retries,
    )

    print("Engineering features...")
    X, y, feature_cols = prepare_dataset(df)
    X_train, X_test, y_train, y_test = split_time_holdout(X, y)

    print("Training model...")
    model = train_model(X, y, full_search=args.full_search)

    print("Evaluating...")
    evaluate_time_holdout(model, X_train, X_test, y_train, y_test)

    print("Saving model...")
    save_model(model, feature_cols)

    print("\nDone.")


if __name__ == "__main__":
    main()
