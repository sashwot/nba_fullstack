import argparse
import json
import os
import time
from datetime import datetime
from pathlib import Path

import joblib
import pandas as pd
import requests
from sklearn.metrics import accuracy_score, log_loss, roc_auc_score
from sklearn.model_selection import train_test_split
from xgboost import XGBClassifier


BACKEND_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = BACKEND_DIR / "data"
DATA_PATH = DATA_DIR / "college_football_games.csv"
MODEL_DIR = BACKEND_DIR / "college_football_model"
MODEL_DIR.mkdir(exist_ok=True)

XGBOOST_MODEL_PATH = MODEL_DIR / "xgb_model.pkl"
XGBOOST_SCHEMA_PATH = MODEL_DIR / "schema.json"
FEATURE_COLS_PATH = MODEL_DIR / "feature_cols.pkl"

DEFAULT_YEARS = [datetime.now().year - 2, datetime.now().year - 1]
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


def _as_bool(value) -> bool:
    if isinstance(value, bool):
        return value
    if pd.isna(value):
        return False
    return str(value).strip().lower() in {"1", "true", "yes", "y"}


def fetch_games(years=None, api_key=None, sleep_seconds=1) -> pd.DataFrame:
    api_key = api_key or os.getenv("COLLEGE_FOOTBALL_DATA_API_KEY")
    if not api_key:
        raise ValueError("Set COLLEGE_FOOTBALL_DATA_API_KEY before refreshing college football data.")

    rows = []
    for year in years or DEFAULT_YEARS:
        response = requests.get(
            "https://api.collegefootballdata.com/games",
            headers={"Authorization": f"Bearer {api_key}"},
            params={"year": year},
            timeout=30,
        )
        response.raise_for_status()
        rows.extend(response.json())
        time.sleep(sleep_seconds)

    return pd.DataFrame(rows)


def normalize_games(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df = df[df["completed"].map(_as_bool)]
    df = df.dropna(subset=["homeTeam", "awayTeam", "homePoints", "awayPoints"])
    df["startDate"] = pd.to_datetime(df["startDate"], errors="coerce", utc=True)
    df = df.dropna(subset=["startDate"]).sort_values("startDate").reset_index(drop=True)
    df["homePoints"] = pd.to_numeric(df["homePoints"], errors="coerce")
    df["awayPoints"] = pd.to_numeric(df["awayPoints"], errors="coerce")
    df["homePregameElo"] = pd.to_numeric(df.get("homePregameElo"), errors="coerce")
    df["awayPregameElo"] = pd.to_numeric(df.get("awayPregameElo"), errors="coerce")
    df["neutralSite"] = df["neutralSite"].map(_as_bool)
    df["conferenceGame"] = df["conferenceGame"].map(_as_bool)
    return df.dropna(subset=["homePoints", "awayPoints"])


def load_data(refresh_data=False, years=None) -> pd.DataFrame:
    if refresh_data:
        df = fetch_games(years=years)
        DATA_DIR.mkdir(exist_ok=True)
        df.to_csv(DATA_PATH, index=False)
        with open(DATA_DIR / "college_football_games.json", "w") as file:
            json.dump(df.to_dict(orient="records"), file, indent=2, default=str)
        return normalize_games(df)

    if not DATA_PATH.exists():
        raise FileNotFoundError(
            f"College football data not found at {DATA_PATH}. "
            "Run with --refresh-data after setting COLLEGE_FOOTBALL_DATA_API_KEY."
        )
    return normalize_games(pd.read_csv(DATA_PATH))


def _team_games(df: pd.DataFrame, team: str) -> pd.DataFrame:
    return df[(df["homeTeam"] == team) | (df["awayTeam"] == team)]


def _points_for(row, team: str) -> float:
    return float(row["homePoints"] if row["homeTeam"] == team else row["awayPoints"])


def _points_allowed(row, team: str) -> float:
    return float(row["awayPoints"] if row["homeTeam"] == team else row["homePoints"])


def _won(row, team: str) -> bool:
    return _points_for(row, team) > _points_allowed(row, team)


def _latest_elo(df: pd.DataFrame, team: str) -> float:
    games = _team_games(df, team)
    if games.empty:
        return 1500.0
    latest = games.iloc[-1]
    if latest["homeTeam"] == team:
        return float(latest["homePregameElo"]) if pd.notna(latest["homePregameElo"]) else 1500.0
    return float(latest["awayPregameElo"]) if pd.notna(latest["awayPregameElo"]) else 1500.0


def build_latest_features(
    df: pd.DataFrame,
    home_team: str,
    away_team: str,
    feature_cols=None,
    neutral_site=False,
    conference_game=False,
) -> pd.DataFrame:
    teams = set(df["homeTeam"]).union(df["awayTeam"])
    if home_team not in teams:
        raise ValueError(f"No game history found for home team: {home_team}")
    if away_team not in teams:
        raise ValueError(f"No game history found for away team: {away_team}")

    home_games = _team_games(df, home_team).tail(10)
    away_games = _team_games(df, away_team).tail(10)
    if len(home_games) < 3 or len(away_games) < 3:
        raise ValueError("Not enough recent history for one or both college football teams.")

    latest_date = df["startDate"].max()
    home_last_date = home_games["startDate"].max()
    away_last_date = away_games["startDate"].max()

    features = {
        "home_points_last5": home_games.tail(5).apply(lambda row: _points_for(row, home_team), axis=1).mean(),
        "away_points_last5": away_games.tail(5).apply(lambda row: _points_for(row, away_team), axis=1).mean(),
        "home_allowed_last5": home_games.tail(5).apply(lambda row: _points_allowed(row, home_team), axis=1).mean(),
        "away_allowed_last5": away_games.tail(5).apply(lambda row: _points_allowed(row, away_team), axis=1).mean(),
        "home_win_pct_last10": home_games.apply(lambda row: _won(row, home_team), axis=1).mean(),
        "away_win_pct_last10": away_games.apply(lambda row: _won(row, away_team), axis=1).mean(),
        "home_rest_days": max(int((latest_date - home_last_date).days), 0),
        "away_rest_days": max(int((latest_date - away_last_date).days), 0),
        "home_elo": _latest_elo(df, home_team),
        "away_elo": _latest_elo(df, away_team),
        "neutral_site": int(neutral_site),
        "conference_game": int(conference_game),
    }
    return pd.DataFrame([features])[feature_cols or FEATURE_COLS]


def prepare_dataset(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series, list[str]]:
    rows = []
    for idx, game in df.iterrows():
        prior = df.iloc[:idx]
        if len(prior) < 20:
            continue
        home_team = game["homeTeam"]
        away_team = game["awayTeam"]
        try:
            features = build_latest_features(
                prior,
                home_team,
                away_team,
                FEATURE_COLS,
                neutral_site=game["neutralSite"],
                conference_game=game["conferenceGame"],
            ).iloc[0].to_dict()
        except ValueError:
            continue
        features["home_win"] = int(float(game["homePoints"]) > float(game["awayPoints"]))
        rows.append(features)

    dataset = pd.DataFrame(rows)
    if dataset.empty:
        raise ValueError("No trainable college football rows could be built from the data.")
    return dataset[FEATURE_COLS], dataset["home_win"], FEATURE_COLS


def split_time_holdout(X: pd.DataFrame, y: pd.Series, test_size=0.2):
    split_at = max(1, int(len(X) * (1 - test_size)))
    return X.iloc[:split_at], X.iloc[split_at:], y.iloc[:split_at], y.iloc[split_at:]


def build_team_stats(df: pd.DataFrame, teams: list[str]) -> list[dict]:
    stats = []
    for team in teams:
        games = _team_games(df, team).tail(10)
        if games.empty:
            stats.append({"team": team, "games": 0})
            continue
        points = games.apply(lambda row: _points_for(row, team), axis=1)
        allowed = games.apply(lambda row: _points_allowed(row, team), axis=1)
        wins = games.apply(lambda row: _won(row, team), axis=1)
        stats.append(
            {
                "team": team,
                "games": int(len(games)),
                "avg_points": round(float(points.mean()), 1),
                "avg_allowed": round(float(allowed.mean()), 1),
                "point_diff": round(float(points.mean() - allowed.mean()), 1),
                "win_pct": round(float(wins.mean()), 3),
                "elo": round(_latest_elo(df, team), 1),
            }
        )
    return stats


def build_team_rankings(df: pd.DataFrame, teams: list[str]) -> list[dict]:
    all_stats = build_team_stats(df, sorted(set(df["homeTeam"]).union(df["awayTeam"])))
    scored = sorted(
        all_stats,
        key=lambda item: (item.get("win_pct", 0), item.get("avg_points", 0) - item.get("avg_allowed", 0), item.get("elo", 0)),
        reverse=True,
    )
    ranks = {item["team"]: idx + 1 for idx, item in enumerate(scored)}
    selected = build_team_stats(df, teams)
    for item in selected:
        item["rank"] = ranks.get(item["team"])
    return selected


def train_xgboost_model(X: pd.DataFrame, y: pd.Series):
    if y.nunique() < 2:
        raise ValueError("Training target has only one class.")
    model = XGBClassifier(
        objective="binary:logistic",
        eval_metric="logloss",
        n_estimators=175,
        learning_rate=0.04,
        max_depth=3,
        subsample=0.9,
        colsample_bytree=0.9,
        random_state=42,
        n_jobs=-1,
    )
    model.fit(X, y)
    return model


def evaluate_model(model, X, y):
    preds = model.predict(X)
    probs = model.predict_proba(X)[:, 1]
    print(f"Accuracy: {accuracy_score(y, preds):.4f}")
    print(f"ROC-AUC : {roc_auc_score(y, probs):.4f}")
    print(f"LogLoss : {log_loss(y, probs):.4f}")


def save_model(model, feature_cols):
    schema = {
        "version": "1.0.0",
        "sport": "college_football",
        "model": "XGBClassifier",
        "target": "home_win",
        "feature_count": len(feature_cols),
        "features": feature_cols,
    }
    joblib.dump(model, XGBOOST_MODEL_PATH)
    joblib.dump(feature_cols, FEATURE_COLS_PATH)
    with open(XGBOOST_SCHEMA_PATH, "w") as file:
        json.dump(schema, file, indent=2)


def parse_args():
    parser = argparse.ArgumentParser(description="Train the college football XGBoost model.")
    parser.add_argument("--refresh-data", action="store_true")
    parser.add_argument("--years", nargs="+", type=int, default=DEFAULT_YEARS)
    return parser.parse_args()


def main():
    args = parse_args()
    df = load_data(refresh_data=args.refresh_data, years=args.years)
    X, y, feature_cols = prepare_dataset(df)
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, shuffle=False)
    model = train_xgboost_model(X_train, y_train)
    evaluate_model(model, X_test, y_test)
    model = train_xgboost_model(X, y)
    save_model(model, feature_cols)
    print(f"Saved model to {XGBOOST_MODEL_PATH}")


if __name__ == "__main__":
    main()
