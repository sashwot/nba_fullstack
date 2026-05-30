import argparse
import json

import joblib
from sklearn.base import clone
from sklearn.ensemble import RandomForestClassifier, VotingClassifier
from sklearn.metrics import accuracy_score, log_loss, roc_auc_score
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

try:
    from .train_model import (
        DEFAULT_YEARS,
        FEATURE_COLS_PATH,
        MODEL_DIR,
        build_team_rankings,
        build_team_stats,
        load_data,
        normalize_college_football_matchup,
        prepare_dataset,
        print_confidence_filtered_evaluation,
        print_confusion_matrix,
        split_time_holdout,
        transform_college_football_features,
    )
except ImportError:
    from train_model import (
        DEFAULT_YEARS,
        FEATURE_COLS_PATH,
        MODEL_DIR,
        build_team_rankings,
        build_team_stats,
        load_data,
        normalize_college_football_matchup,
        prepare_dataset,
        print_confidence_filtered_evaluation,
        print_confusion_matrix,
        split_time_holdout,
        transform_college_football_features,
    )


COMBINED_MODEL_PATH = MODEL_DIR / "combined_model.pkl"
COMBINED_SCHEMA_PATH = MODEL_DIR / "combined_schema.json"


# Function: build_combined_model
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
        n_jobs=1,
    )


# Function: train_combined_model
def train_combined_model(X, y):
    if len(X) < 6:
        raise ValueError(f"Need at least 6 trainable rows for combined model training; got {len(X)}.")
    if y.nunique() < 2:
        raise ValueError("Training target has only one class.")
    model = build_combined_model()
    model.fit(X, y)
    return model


# Function: evaluate_model
def evaluate_model(model, X, y, label="COMBINED MODEL PERFORMANCE"):
    preds = model.predict(X)
    probs = model.predict_proba(X)[:, 1]
    print(f"\n===== {label} =====")
    print(f"Accuracy: {accuracy_score(y, preds):.4f}")
    print(f"ROC-AUC : {roc_auc_score(y, probs):.4f}")
    print(f"LogLoss : {log_loss(y, probs):.4f}")
    print_confusion_matrix(y, preds, "Combined confusion matrix")
    print_confidence_filtered_evaluation(y, probs, "Combined confidence-filtered picks")


# Function: evaluate_time_holdout
def evaluate_time_holdout(model, X_train, X_test, y_train, y_test):
    holdout_model = clone(model)
    holdout_model.fit(X_train, y_train)
    evaluate_model(holdout_model, X_test, y_test, "TIME HOLDOUT PERFORMANCE")
    return holdout_model


# Function: save_combined_model
def save_combined_model(model, feature_cols):
    schema = {
        "version": "combined-v1",
        "sport": "college_football",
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


# Function: load_combined_artifacts
def load_combined_artifacts():
    if not COMBINED_MODEL_PATH.exists():
        raise FileNotFoundError(
            f"Combined model not found at {COMBINED_MODEL_PATH}. "
            "Run `python3 backend/sports/collageFootball/combined_model.py` first."
        )
    model = joblib.load(COMBINED_MODEL_PATH)
    feature_cols = joblib.load(FEATURE_COLS_PATH)
    with open(COMBINED_SCHEMA_PATH) as file:
        schema = json.load(file)
    return model, feature_cols, schema


# Function: build_prediction_features
def build_prediction_features(home_team, away_team, feature_cols, neutral_site=False, conference_game=False):
    df = load_data(refresh_data=False)
    if df.empty:
        raise ValueError("College football game data is empty. Refresh model data first.")
    return transform_college_football_features(
        df,
        home_team,
        away_team,
        feature_cols,
        neutral_site=neutral_site,
        conference_game=conference_game,
    )


# Function: predict_game
def predict_game(home_team, away_team, neutral_site=False, conference_game=False):
    model, feature_cols, schema = load_combined_artifacts()
    df = load_data(refresh_data=False)
    home_team, away_team = normalize_college_football_matchup(df, home_team, away_team)
    input_df = transform_college_football_features(
        df,
        home_team,
        away_team,
        feature_cols,
        neutral_site=neutral_site,
        conference_game=conference_game,
    )
    prob = model.predict_proba(input_df)[0]

    home_prob = round(float(prob[1]), 4)
    away_prob = round(float(prob[0]), 4)
    predicted_winner = home_team if home_prob >= 0.5 else away_team
    max_prob = max(home_prob, away_prob)
    confidence = "High" if max_prob >= 0.75 else "Medium" if max_prob >= 0.60 else "Low"

    return {
        "home_team": home_team,
        "away_team": away_team,
        "home_win_probability": home_prob,
        "away_win_probability": away_prob,
        "predicted_winner": predicted_winner,
        "confidence": confidence,
        "model_version": schema["version"],
        "team_stats": build_team_stats(df, [home_team, away_team]),
        "team_rankings": build_team_rankings(df, [home_team, away_team]),
    }


# Function: parse_args
def parse_args():
    parser = argparse.ArgumentParser(
        description="Train a combined college football model using Random Forest, XGBoost, and Neural Network."
    )
    parser.add_argument("--refresh-data", action="store_true")
    parser.add_argument("--seasons", nargs="+", type=int, default=DEFAULT_YEARS)
    parser.add_argument(
        "--source",
        choices=["cfbd", "ncaa"],
        default="cfbd",
        help="Use CollegeFootballData with an API key or the public NCAA scoreboard API.",
    )
    parser.add_argument(
        "--all-divisions",
        action="store_true",
        help="Train on every classification instead of the default FBS-only dataset.",
    )
    return parser.parse_args()


# Function: main
def main():
    args = parse_args()
    df = load_data(
        refresh_data=args.refresh_data,
        years=args.seasons,
        fbs_only=not args.all_divisions,
        source=args.source,
    )
    X, y, feature_cols = prepare_dataset(df)
    X_train, X_test, y_train, y_test = split_time_holdout(X, y)
    model = train_combined_model(X, y)
    evaluate_time_holdout(model, X_train, X_test, y_train, y_test)
    save_combined_model(model, feature_cols)
    print(f"Saved combined model to {COMBINED_MODEL_PATH}")


if __name__ == "__main__":
    main()
