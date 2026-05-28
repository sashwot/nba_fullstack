import json

import joblib

try:
    from .train_model import MODEL_DIR, load_data, transform_nba_prediction_features
except ImportError:
    from train_model import MODEL_DIR, load_data, transform_nba_prediction_features


XGBOOST_MODEL_PATH = MODEL_DIR / "xgb_model.pkl"
XGBOOST_SCHEMA_PATH = MODEL_DIR / "schema.json"
FEATURE_COLS_PATH = MODEL_DIR / "feature_cols.pkl"


# Function: load_xgboost_artifacts
def load_xgboost_artifacts():
    if not XGBOOST_MODEL_PATH.exists():
        raise FileNotFoundError(
            f"XGBoost model not found at {XGBOOST_MODEL_PATH}. "
            "Run `python3 backend/sports/nba/train_model.py` first."
        )

    model = joblib.load(XGBOOST_MODEL_PATH)
    feature_cols = joblib.load(FEATURE_COLS_PATH)

    with open(XGBOOST_SCHEMA_PATH) as file:
        schema = json.load(file)

    return model, feature_cols, schema


# Function: build_prediction_features
def build_prediction_features(home_team, away_team, feature_cols):
    df = load_data(include_today=False)
    if df.empty:
        raise ValueError("NBA game data is empty. Refresh model data first.")

    return transform_nba_prediction_features(df, home_team, away_team, feature_cols)


# Function: predict_game
def predict_game(home_team, away_team):
    model, feature_cols, schema = load_xgboost_artifacts()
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
        "model_version": schema.get("version"),
    }
