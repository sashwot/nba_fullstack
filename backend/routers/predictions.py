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
from sports.collageFootball.combined_model import predict_game as predict_college_football_combined
from sports.collageFootball.train_model import (
    build_team_rankings as build_college_football_rankings,
    load_data as load_college_football_data,
)
from sports.collageFootball.xgboost_model import predict_game as predict_college_football_xgboost
import joblib, os, pandas as pd, json

router = APIRouter(prefix="/api/predictions", tags=["predictions"])

# Load model artifacts
BASE          = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "nba_model")
DATA_PATH     = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "nba_games.csv")
xgb_model     = joblib.load(f"{BASE}/xgb_model.pkl")
feature_cols  = joblib.load(f"{BASE}/feature_cols.pkl")
with open(f"{BASE}/schema.json") as f:
    schema = json.load(f)

combined_model = None
combined_feature_cols = None
combined_schema = None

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


def team_code(team: str) -> str:
    return TEAM_NAME_TO_CODE.get(team, team).upper()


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


def build_model_features(req: PredictionRequest) -> pd.DataFrame:
    df = pd.read_csv(DATA_PATH)
    if df.empty:
        raise HTTPException(status_code=500, detail="NBA game data is empty. Refresh model data first.")

    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date").reset_index(drop=True)

    home = team_code(req.home_team)
    away = team_code(req.away_team)
    teams = set(df["home_team"]).union(df["away_team"])

    if home not in teams:
        raise HTTPException(status_code=400, detail=f"No game history found for home team: {req.home_team}")
    if away not in teams:
        raise HTTPException(status_code=400, detail=f"No game history found for away team: {req.away_team}")

    home_games = df[df["home_team"] == home].tail(10)
    away_games = df[df["away_team"] == away].tail(10)

    if len(home_games) < 5 or len(away_games) < 5:
        raise HTTPException(
            status_code=400,
            detail="Not enough recent home/away history for these teams. Refresh with more games.",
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
        team_stats           = result.get("team_stats"),
        team_rankings        = result.get("team_rankings"),
        created_at           = record.created_at,
    )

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
