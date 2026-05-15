import argparse
import json
from pathlib import Path

import joblib
import pandas as pd
from sklearn.base import clone
from sklearn.ensemble import RandomForestClassifier, VotingClassifier
from sklearn.metrics import accuracy_score, log_loss, roc_auc_score
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

from .train_model import (
    DEFAULT_SEASONS,
    MODEL_DIR,
    DATA_PATH,
    load_data,
    prepare_dataset,
    split_time_holdout,
)


COMBINED_MODEL_PATH = MODEL_DIR / "combined_model.pkl"
COMBINED_SCHEMA_PATH = MODEL_DIR / "combined_schema.json"
FEATURE_COLS_PATH = MODEL_DIR / "feature_cols.pkl"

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


def team_code(team):
    return TEAM_NAME_TO_CODE.get(team, team).upper()


def build_combined_model():
    random_forest = RandomForestClassifier(
        n_estimators=300,
        max_depth=8,
        min_samples_leaf=3,
        class_weight="balanced",
        random_state=42,
        n_jobs=-1,
    )

    xgboost = XGBClassifier(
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

    neural_network = Pipeline(
        steps=[
            ("scaler", StandardScaler()),
            (
                "mlp",
                MLPClassifier(
                    hidden_layer_sizes=(64, 32),
                    activation="relu",
                    alpha=0.001,
                    learning_rate_init=0.001,
                    max_iter=1000,
                    early_stopping=True,
                    random_state=42,
                ),
            ),
        ]
    )

    return VotingClassifier(
        estimators=[
            ("random_forest", random_forest),
            ("xgboost", xgboost),
            ("neural_network", neural_network),
        ],
        voting="soft",
        weights=[1, 2, 1],
        n_jobs=-1,
    )


def train_combined_model(X, y):
    if len(X) < 6:
        raise ValueError(
            f"Need at least 6 trainable rows for combined model training; got {len(X)}."
        )

    if y.nunique() < 2:
        raise ValueError(
            "Training target has only one class. Include both home wins and away wins "
            "in nba_games.csv before training."
        )

    model = build_combined_model()
    model.fit(X, y)
    return model


def evaluate_model(model, X, y, label="COMBINED MODEL PERFORMANCE"):
    preds = model.predict(X)
    probs = model.predict_proba(X)[:, 1]

    print(f"\n===== {label} =====")
    print(f"Accuracy: {accuracy_score(y, preds):.4f}")
    print(f"ROC-AUC : {roc_auc_score(y, probs):.4f}")
    print(f"LogLoss : {log_loss(y, probs):.4f}")


def evaluate_time_holdout(model, X_train, X_test, y_train, y_test):
    holdout_model = clone(model)
    holdout_model.fit(X_train, y_train)
    evaluate_model(holdout_model, X_test, y_test, "TIME HOLDOUT PERFORMANCE")
    return holdout_model


def save_combined_model(model, feature_cols):
    schema = {
        "version": "combined-v1",
        "models": ["RandomForestClassifier", "XGBClassifier", "MLPClassifier"],
        "target": "home_win",
        "feature_count": len(feature_cols),
        "features": feature_cols,
    }

    MODEL_DIR.mkdir(exist_ok=True)
    joblib.dump(model, COMBINED_MODEL_PATH)
    joblib.dump(feature_cols, FEATURE_COLS_PATH)

    with open(COMBINED_SCHEMA_PATH, "w") as file:
        json.dump(schema, file, indent=2)

    print(f"\nSaved combined model to: {COMBINED_MODEL_PATH}")
    print(f"Saved features to: {FEATURE_COLS_PATH}")
    print(f"Saved schema to: {COMBINED_SCHEMA_PATH}")


def load_combined_artifacts():
    if not COMBINED_MODEL_PATH.exists():
        raise FileNotFoundError(
            f"Combined model not found at {COMBINED_MODEL_PATH}. "
            "Run `python combined_model.py` from the backend directory first."
        )

    model = joblib.load(COMBINED_MODEL_PATH)
    feature_cols = joblib.load(FEATURE_COLS_PATH)

    with open(COMBINED_SCHEMA_PATH) as file:
        schema = json.load(file)

    return model, feature_cols, schema


def add_latest_elo(df, k=20, initial_rating=1500):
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


def build_prediction_features(home_team, away_team, feature_cols):
    df = pd.read_csv(DATA_PATH)
    if df.empty:
        raise ValueError("NBA game data is empty. Refresh model data first.")

    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date").reset_index(drop=True)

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
    ratings = add_latest_elo(df)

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


def predict_game(home_team, away_team):
    model, feature_cols, schema = load_combined_artifacts()
    input_df = build_prediction_features(home_team, away_team, feature_cols)
    prob = model.predict_proba(input_df)[0]

    home_prob = round(float(prob[1]), 4)
    away_prob = round(float(prob[0]), 4)
    predicted_winner = home_team if home_prob >= 0.5 else away_team
    max_prob = max(home_prob, away_prob)
    confidence = "High" if max_prob >= 0.75 else "Medium" if max_prob >= 0.60 else "Low"

    return {
        "home_win_probability": home_prob,
        "away_win_probability": away_prob,
        "predicted_winner": predicted_winner,
        "confidence": confidence,
        "model_version": schema["version"],
    }


def parse_args():
    parser = argparse.ArgumentParser(
        description="Train a combined NBA model using Random Forest, XGBoost, and Neural Network."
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
        help="NBA seasons to fetch, e.g. --seasons 2022-23 2023-24 2024-25.",
    )
    parser.add_argument(
        "--skip-today",
        action="store_true",
        help="Do not append completed games from today's NBA Live scoreboard.",
    )
    parser.add_argument(
        "--max-games",
        type=int,
        default=400,
        help="Maximum completed games to fetch through the NBA Live fallback.",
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
    )

    print("Engineering features...")
    X, y, feature_cols = prepare_dataset(df)
    X_train, X_test, y_train, y_test = split_time_holdout(X, y)

    print("Training combined model...")
    model = train_combined_model(X, y)

    print("Evaluating...")
    evaluate_time_holdout(model, X_train, X_test, y_train, y_test)

    print("Saving combined model...")
    save_combined_model(model, feature_cols)

    print("\nDone.")


if __name__ == "__main__":
    main()
