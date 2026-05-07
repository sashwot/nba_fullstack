from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from core.database import get_db
from core.auth import get_current_user
from models.user import User
from models.prediction import Prediction
from schemas.prediction import PredictionRequest, PredictionResponse, PredictionHistory
import joblib, os, pandas as pd, json

router = APIRouter(prefix="/api/predictions", tags=["predictions"])

# Load model artifacts
BASE          = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "nba_model")
model         = joblib.load(f"{BASE}/xgb_model.pkl")
feature_cols  = joblib.load(f"{BASE}/feature_cols.pkl")
with open(f"{BASE}/schema.json") as f:
    schema = json.load(f)

def run_model(req: PredictionRequest) -> dict:
    data = {k: getattr(req, k) for k in feature_cols if hasattr(req, k)}
    df   = pd.DataFrame([data])[feature_cols]
    prob = model.predict_proba(df)[0]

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
        "model_version"       : schema["version"],
    }

@router.post("/predict", response_model=PredictionResponse)
def predict(
    req    : PredictionRequest,
    db     : Session = Depends(get_db),
    user   : User    = Depends(get_current_user)
):
    result = run_model(req)

    # Persist to MySQL
    record = Prediction(
        user_id              = user.id,
        home_team            = req.home_team,
        away_team            = req.away_team,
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
        created_at           = record.created_at,
    )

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
