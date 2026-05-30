from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from core.database import get_db
from core.auth import get_current_user
from models.user import User
from models.prediction import Prediction
from schemas.prediction import PredictionRequest, PredictionResponse, PredictionHistory
from sports.nba.combined_model import (
    build_prediction_features as build_combined_features,
    load_combined_artifacts,
)
from sports.nba.train_model import (
    load_data as load_nba_data,
    transform_nba_prediction_features,
)
from sports.collageFootball.combined_model import predict_game as predict_college_football_combined
from sports.collageFootball.train_model import (
    build_team_rankings as build_college_football_rankings,
    load_data as load_college_football_data,
)
from sports.collageFootball.xgboost_model import predict_game as predict_college_football_xgboost
import joblib, os, json

router = APIRouter(prefix="/api/predictions", tags=["predictions"])

# Load model artifacts
BASE          = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "nba_model")
xgb_model     = joblib.load(f"{BASE}/xgb_model.pkl")
feature_cols  = joblib.load(f"{BASE}/feature_cols.pkl")
with open(f"{BASE}/schema.json") as f:
    schema = json.load(f)

combined_model = None
combined_feature_cols = None
combined_schema = None

# Function: build_model_features
def build_model_features(req: PredictionRequest):
    try:
        df = load_nba_data(include_today=False)
        return transform_nba_prediction_features(df, req.home_team, req.away_team, feature_cols)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

# Function: run_model
def run_model(req: PredictionRequest) -> dict:
    global combined_model, combined_feature_cols, combined_schema

    if req.sport == "college_football":
        try:
            predict_college_football = (
                predict_college_football_combined
                if req.model_type == "combined"
                else predict_college_football_xgboost
            )
            return predict_college_football(
                req.home_team,
                req.away_team,
                neutral_site=req.neutral_site,
                conference_game=req.conference_game,
            )
        except FileNotFoundError as exc:
            raise HTTPException(
                status_code=500,
                detail=(
                    "College football model is not trained yet. Run "
                    "`python3 backend/sports/collageFootball/train_model.py` and "
                    "`python3 backend/sports/collageFootball/combined_model.py`."
                ),
            ) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    if req.model_type == "combined":
        try:
            if combined_model is None:
                combined_model, combined_feature_cols, combined_schema = load_combined_artifacts()
            input_df = build_combined_features(req.home_team, req.away_team, combined_feature_cols)
            prob = combined_model.predict_proba(input_df)[0]
            model_version = combined_schema["version"]
        except FileNotFoundError as exc:
            raise HTTPException(
                status_code=500,
                detail="Combined model is not trained yet. Run `python3 combined_model.py` in backend.",
            ) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    else:
        input_df = build_model_features(req)
        prob = xgb_model.predict_proba(input_df)[0]
        model_version = schema["version"]

    home_prob = round(float(prob[1]), 4)
    away_prob = round(float(prob[0]), 4)
    winner    = req.home_team if home_prob >= 0.5 else req.away_team

    max_prob = max(home_prob, away_prob)
    confidence = "High" if max_prob >= 0.75 else "Medium" if max_prob >= 0.60 else "Low"

    return {
        "home_win_probability": home_prob,
        "away_win_probability": away_prob,
        "predicted_winner"    : winner,
        "confidence"          : confidence,
        "model_version"       : model_version,
    }

# Function: predict
@router.post("/predict", response_model=PredictionResponse)
def predict(
    req    : PredictionRequest,
    db     : Session = Depends(get_db),
    user   : User    = Depends(get_current_user)
):
    result = run_model(req)
    home_team = result.get("home_team", req.home_team)
    away_team = result.get("away_team", req.away_team)

    # Persist to MySQL
    record = Prediction(
        user_id              = user.id,
        home_team            = home_team,
        away_team            = away_team,
        home_win_probability = result["home_win_probability"],
        away_win_probability = result["away_win_probability"],
        predicted_winner     = result["predicted_winner"],
        confidence           = result["confidence"],
        model_version        = result["model_version"],
        input_features       = req.model_dump(),
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    return PredictionResponse(
        id                   = record.id,
        home_team            = record.home_team,
        away_team            = record.away_team,
        home_win_probability = record.home_win_probability,
        away_win_probability = record.away_win_probability,
        predicted_winner     = record.predicted_winner,
        confidence           = record.confidence,
        model_version        = record.model_version,
        team_stats           = result.get("team_stats"),
        team_rankings        = result.get("team_rankings"),
        created_at           = record.created_at,
    )

# Function: team_rankings
@router.get("/team-rankings")
def team_rankings(
    sport: str,
    teams: str,
    user: User = Depends(get_current_user),
):
    team_names = [team.strip() for team in teams.split(",") if team.strip()]
    if not team_names:
        raise HTTPException(status_code=400, detail="Select at least one team.")

    if sport == "college_football":
        df = load_college_football_data(refresh_data=False)
        return {
            "sport": sport,
            "rankings": build_college_football_rankings(df, team_names),
        }

    raise HTTPException(status_code=400, detail="Team rankings are only available for college football through this endpoint.")

# Function: history
@router.get("/history", response_model=PredictionHistory)
def history(
    page    : int     = 1,
    per_page: int     = 10,
    db      : Session = Depends(get_db),
    user    : User    = Depends(get_current_user)
):
    offset = (page - 1) * per_page
    total  = db.query(Prediction).filter(Prediction.user_id == user.id).count()
    rows   = (db.query(Prediction)
               .filter(Prediction.user_id == user.id)
               .order_by(Prediction.created_at.desc())
               .offset(offset).limit(per_page).all())

    return PredictionHistory(
        predictions = [PredictionResponse.model_validate(r) for r in rows],
        total       = total,
        page        = page,
        per_page    = per_page,
    )

# Function: delete_prediction
@router.delete("/{prediction_id}", status_code=204)
def delete_prediction(
    prediction_id: int,
    db  : Session = Depends(get_db),
    user: User    = Depends(get_current_user)
):
    record = db.query(Prediction).filter(
        Prediction.id == prediction_id,
        Prediction.user_id == user.id
    ).first()
    if not record:
        raise HTTPException(status_code=404, detail="Prediction not found")
    db.delete(record)
    db.commit()

# Function: user_stats
@router.get("/stats")
def user_stats(
    db  : Session = Depends(get_db),
    user: User    = Depends(get_current_user)
):
    preds = db.query(Prediction).filter(Prediction.user_id == user.id).all()
    if not preds:
        return {"total": 0, "home_win_rate": 0, "high_confidence": 0}

    home_wins     = sum(1 for p in preds if p.predicted_winner == p.home_team)
    high_conf     = sum(1 for p in preds if p.confidence == "High")
    return {
        "total"          : len(preds),
        "home_win_rate"  : round(home_wins / len(preds) * 100, 1),
        "high_confidence": high_conf,
        "avg_home_prob"  : round(sum(p.home_win_probability for p in preds) / len(preds) * 100, 1),
    }
