import argparse
import json

import joblib
import pandas as pd
from sklearn.base import clone
from sklearn.ensemble import RandomForestClassifier, StackingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import RocCurveDisplay
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

from .train_model import (
    DEFAULT_SEASONS,
    MODEL_DIR,
    build_feature_dataset,
    evaluate_baselines,
    evaluate_season_backtests,
    load_data,
    print_metrics,
    print_confusion_matrix,
    print_confidence_filtered_evaluation,
    prediction_metrics,
    select_feature_cols,
    select_features_by_validation,
    split_train_validation_test,
    transform_nba_prediction_features,
)


COMBINED_MODEL_PATH = MODEL_DIR / "combined_model.pkl"
COMBINED_SCHEMA_PATH = MODEL_DIR / "combined_schema.json"
FEATURE_COLS_PATH = MODEL_DIR / "feature_cols.pkl"


# Function: build_base_models
def build_base_models():
    return {
        "random_forest": RandomForestClassifier(
            n_estimators=300,
            max_depth=8,
            min_samples_leaf=3,
            class_weight="balanced",
            random_state=42,
            n_jobs=-1,
        ),
        "xgboost": XGBClassifier(
            objective="binary:logistic",
            eval_metric="logloss",
            n_estimators=175,
            learning_rate=0.04,
            max_depth=3,
            subsample=0.9,
            colsample_bytree=0.9,
            random_state=42,
            n_jobs=-1,
        ),
        "logistic_regression": Pipeline(
            steps=[
                ("scaler", StandardScaler()),
                (
                    "logistic",
                    LogisticRegression(
                        class_weight="balanced",
                        max_iter=10000,
                        random_state=42,
                        solver="liblinear",
                    ),
                ),
            ]
        ),
    }


# Function: build_combined_model
def build_combined_model():
    base_models = build_base_models()
    final_estimator = LogisticRegression(
        class_weight="balanced",
        max_iter=10000,
        random_state=42,
        solver="liblinear",
    )

    return StackingClassifier(
        estimators=list(base_models.items()),
        final_estimator=final_estimator,
        stack_method="predict_proba",
        passthrough=True,
        cv=5,
        n_jobs=1,
    )


# Function: train_combined_model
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


# Function: evaluate_model
def evaluate_model(model, X, y, label="COMBINED MODEL PERFORMANCE", plot_roc=False):
    preds = model.predict(X)
    probs = model.predict_proba(X)[:, 1]

    print(f"\n===== {label} =====")
    print_metrics("Combined", prediction_metrics(y, preds, probs))
    print_confusion_matrix(y, preds, "Combined confusion matrix")
    print_confidence_filtered_evaluation(y, probs, "Combined confidence-filtered picks")

    if plot_roc:
        import matplotlib.pyplot as plt

        RocCurveDisplay.from_estimator(model, X, y)
        plt.title(f"{label} - ROC Curve")
        plt.plot([0, 1], [0, 1], "k--")
        plt.show()


# Function: evaluate_time_holdout
def evaluate_time_holdout(model, X_train, X_test, y_train, y_test):
    holdout_model = clone(model)
    holdout_model.fit(X_train, y_train)
    evaluate_model(holdout_model, X_test, y_test, "TIME HOLDOUT PERFORMANCE")
    return holdout_model


# Function: evaluate_base_models
def evaluate_base_models(X_train, X_test, y_train, y_test):
    print("\n===== BASE MODEL PERFORMANCE =====")
    for label, estimator in build_base_models().items():
        model = clone(estimator)
        model.fit(X_train, y_train)
        preds = model.predict(X_test)
        probs = model.predict_proba(X_test)[:, 1]
        print_metrics(label, prediction_metrics(y_test, preds, probs))


# Function: save_combined_model
def save_combined_model(model, feature_cols):
    schema = {
        "version": "stacked-v1",
        "models": ["RandomForestClassifier", "XGBClassifier", "LogisticRegression"],
        "meta_model": "LogisticRegression",
        "ensemble": "StackingClassifier",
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


# Function: load_combined_artifacts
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


# Function: build_prediction_features
def build_prediction_features(home_team, away_team, feature_cols):
    df = load_data(include_today=False)
    return transform_nba_prediction_features(df, home_team, away_team, feature_cols)


# Function: predict_game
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


# Function: parse_args
def parse_args():
    parser = argparse.ArgumentParser(
        description="Train a stacked NBA model using Random Forest, XGBoost, and Logistic Regression."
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
    )

    print("Engineering features...")
    feature_df = build_feature_dataset(df)
    feature_cols = select_feature_cols(feature_df)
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
    X_train = X_train[feature_cols]
    X_val = X_val[feature_cols]
    X_test = X_test[feature_cols]
    X_fit = pd.concat([X_train, X_val])
    y_fit = pd.concat([y_train, y_val])

    print("Training combined model...")
    model = train_combined_model(X_fit, y_fit)

    print("Evaluating...")
    evaluate_model(model, X_test, y_test, "FINAL TEST PERFORMANCE")
    evaluate_base_models(X_fit, X_test, y_fit, y_test)
    evaluate_baselines(X_fit, X_test, y_fit, y_test)
    evaluate_season_backtests(model, feature_df, feature_cols)

    print("Saving combined model...")
    save_combined_model(model, feature_cols)

    print("\nDone.")


if __name__ == "__main__":
    main()
