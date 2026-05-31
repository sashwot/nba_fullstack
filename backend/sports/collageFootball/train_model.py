import argparse
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import requests
from sklearn.metrics import accuracy_score, confusion_matrix, log_loss, roc_auc_score
from sklearn.model_selection import train_test_split
from xgboost import XGBClassifier

BACKEND_DIR = Path(__file__).resolve().parents[2]
if str(BACKEND_DIR) not in sys.path:
    sys.path.append(str(BACKEND_DIR))

from data_quality.collage_football_quality import (
    CLEAN_DATA_PATH,
    clean_dataframe as clean_college_football_dataframe,
    load_cleaned_data as load_cleaned_college_football_data,
    save_cleaned_data as save_cleaned_college_football_data,
)


DATA_DIR = BACKEND_DIR / "data"
DATA_PATH = DATA_DIR / "college_football_games.csv"
MODEL_DIR = BACKEND_DIR / "college_football_model"
MODEL_DIR.mkdir(exist_ok=True)
NCAA_API_BASE_URL = "https://ncaa-api.henrygd.me"

XGBOOST_MODEL_PATH = MODEL_DIR / "xgb_model.pkl"
XGBOOST_SCHEMA_PATH = MODEL_DIR / "schema.json"
FEATURE_COLS_PATH = MODEL_DIR / "feature_cols.pkl"

DEFAULT_YEARS = list(range(datetime.now().year - 8, datetime.now().year))
FBS_CLASSIFICATION = "fbs"
SPREAD_COLUMNS = ("homeSpread", "home_spread", "homePregameSpread", "spread")
OPTIONAL_TEAM_STATS = {
    "offensive_efficiency": (
        ("homeOffensiveEfficiency", "home_offensive_efficiency", "homeOffensiveEpa", "home_offensive_epa"),
        ("awayOffensiveEfficiency", "away_offensive_efficiency", "awayOffensiveEpa", "away_offensive_epa"),
    ),
    "defensive_efficiency": (
        ("homeDefensiveEfficiency", "home_defensive_efficiency", "homeDefensiveEpa", "home_defensive_epa"),
        ("awayDefensiveEfficiency", "away_defensive_efficiency", "awayDefensiveEpa", "away_defensive_epa"),
    ),
}

COLLEGE_FOOTBALL_TEAM_ALIASES = {
    "arizona state": "Arizona St.",
    "army": "Army West Point",
    "army black knights": "Army West Point",
    "boise state": "Boise St.",
    "florida state": "Florida St.",
    "fsu": "Florida St.",
    "iowa state": "Iowa St.",
    "kansas state": "Kansas St.",
    "miami": "Miami (FL)",
    "miami fl": "Miami (FL)",
    "miami florida": "Miami (FL)",
    "ohio state": "Ohio St.",
    "penn state": "Penn St.",
    "usc": "Southern California",
}
FEATURE_COLS = [
    "home_points_last5",
    "away_points_last5",
    "home_allowed_last5",
    "away_allowed_last5",
    "home_point_diff_last5",
    "away_point_diff_last5",
    "point_diff_gap",
    "home_win_pct_last10",
    "away_win_pct_last10",
    "home_rest_days",
    "away_rest_days",
    "home_elo",
    "away_elo",
    "elo_diff",
    "home_pregame_elo_missing",
    "away_pregame_elo_missing",
    "pregame_spread",
    "home_spread_missing",
    "attendance",
    "attendance_missing",
    "home_offensive_efficiency",
    "away_offensive_efficiency",
    "offensive_efficiency_diff",
    "home_offensive_efficiency_missing",
    "away_offensive_efficiency_missing",
    "home_defensive_efficiency",
    "away_defensive_efficiency",
    "defensive_efficiency_diff",
    "home_defensive_efficiency_missing",
    "away_defensive_efficiency_missing",
    "same_conference",
    "same_classification",
    "neutral_site",
    "conference_game",
]


# Function: _team_key
def _team_key(team_name: str) -> str:
    return (
        str(team_name)
        .strip()
        .lower()
        .replace(".", "")
        .replace("(", "")
        .replace(")", "")
        .replace("-", " ")
    )


# Function: normalize_college_football_team_name
def normalize_college_football_team_name(team_name: str, teams=None) -> str:
    if teams and team_name in teams:
        return team_name

    team_key = _team_key(team_name)
    canonical = COLLEGE_FOOTBALL_TEAM_ALIASES.get(team_key)
    if canonical and (not teams or canonical in teams):
        return canonical

    if teams:
        team_lookup = {_team_key(team): team for team in teams}
        return team_lookup.get(team_key, team_name)

    return canonical or team_name


# Function: normalize_college_football_matchup
def normalize_college_football_matchup(df: pd.DataFrame, home_team: str, away_team: str) -> tuple[str, str]:
    teams = set(df["homeTeam"]).union(df["awayTeam"])
    return (
        normalize_college_football_team_name(home_team, teams),
        normalize_college_football_team_name(away_team, teams),
    )


# Function: _as_bool
def _as_bool(value) -> bool:
    if isinstance(value, bool):
        return value
    if pd.isna(value):
        return False
    return str(value).strip().lower() in {"1", "true", "yes", "y"}


# Function: _conference_name
def _conference_name(team):
    conferences = team.get("conferences") or []
    if not conferences:
        return None
    return conferences[0].get("conferenceName")


# Function: _team_name
def _team_name(team):
    names = team.get("names") or {}
    return names.get("short") or names.get("full") or names.get("seo")


# Function: _score
def _score(value):
    return pd.to_numeric(value, errors="coerce")


# Function: _ncaa_game_to_training_row
def _ncaa_game_to_training_row(game_payload, season, week):
    game = game_payload.get("game", game_payload)
    if str(game.get("gameState", "")).lower() not in {"final", "game over"}:
        return None

    home = game.get("home") or {}
    away = game.get("away") or {}
    home_points = _score(home.get("score"))
    away_points = _score(away.get("score"))
    if pd.isna(home_points) or pd.isna(away_points):
        return None

    return {
        "id": game.get("gameID"),
        "season": season,
        "week": week,
        "seasonType": "regular",
        "startDate": game.get("startDate"),
        "startTimeTBD": False,
        "completed": True,
        "neutralSite": False,
        "conferenceGame": _conference_name(home) == _conference_name(away),
        "attendance": None,
        "venueId": None,
        "venue": None,
        "homeId": None,
        "homeTeam": _team_name(home),
        "homeClassification": "fbs",
        "homeConference": _conference_name(home),
        "homePoints": home_points,
        "homeLineScores": None,
        "homePostgameWinProbability": None,
        "homePregameElo": None,
        "homePostgameElo": None,
        "awayId": None,
        "awayTeam": _team_name(away),
        "awayClassification": "fbs",
        "awayConference": _conference_name(away),
        "awayPoints": away_points,
        "awayLineScores": None,
        "awayPostgameWinProbability": None,
        "awayPregameElo": None,
        "awayPostgameElo": None,
        "excitementIndex": None,
        "highlights": None,
        "notes": game.get("title"),
    }


# Function: _ncaa_week_path
def _ncaa_week_path(week) -> str:
    return f"{week:02d}" if isinstance(week, int) else str(week)


# Function: fetch_games_from_ncaa_api
def fetch_games_from_ncaa_api(years=None, weeks=None, sleep_seconds=0.25) -> pd.DataFrame:
    weeks = weeks or [*range(1, 17), "P"]
    rows = []
    for year in years or DEFAULT_YEARS:
        for week in weeks:
            response = requests.get(
                f"{NCAA_API_BASE_URL}/scoreboard/football/fbs/{year}/{_ncaa_week_path(week)}/all-conf",
                timeout=30,
            )
            response.raise_for_status()
            for game in response.json().get("games", []):
                row = _ncaa_game_to_training_row(game, year, week)
                if row:
                    rows.append(row)
            time.sleep(sleep_seconds)

    return pd.DataFrame(rows)


# Function: fetch_games
def fetch_games(years=None, api_key=None, sleep_seconds=1, source="cfbd") -> pd.DataFrame:
    if source == "ncaa":
        return fetch_games_from_ncaa_api(years=years, sleep_seconds=sleep_seconds)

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


# Function: clean_college_football_games
def clean_college_football_games(df: pd.DataFrame, fbs_only=True) -> pd.DataFrame:
    df, _ = clean_college_football_dataframe(df)
    if fbs_only:
        df = df[
            (df["homeClassification"].str.lower() == FBS_CLASSIFICATION)
            & (df["awayClassification"].str.lower() == FBS_CLASSIFICATION)
        ]
    return df.sort_values("startDate").reset_index(drop=True)


normalize_games = clean_college_football_games


# Function: load_data
def load_data(refresh_data=False, years=None, fbs_only=True, source="cfbd") -> pd.DataFrame:
    if refresh_data:
        df = fetch_games(years=years, source=source)
        DATA_DIR.mkdir(exist_ok=True)
        df.to_csv(DATA_PATH, index=False)
        with open(DATA_DIR / "college_football_games.json", "w") as file:
            json.dump(df.to_dict(orient="records"), file, indent=2, default=str)
        cleaned_df = clean_college_football_games(df, fbs_only=fbs_only)
        save_cleaned_college_football_data(cleaned_df)
        return cleaned_df

    if CLEAN_DATA_PATH.exists():
        return clean_college_football_games(load_cleaned_college_football_data(), fbs_only=fbs_only)

    if not DATA_PATH.exists():
        raise FileNotFoundError(
            f"College football data not found at {DATA_PATH}. "
            "Run with --refresh-data after setting COLLEGE_FOOTBALL_DATA_API_KEY."
        )
    cleaned_df = clean_college_football_games(pd.read_csv(DATA_PATH), fbs_only=fbs_only)
    save_cleaned_college_football_data(cleaned_df)
    return cleaned_df


# Function: _team_games
def _team_games(df: pd.DataFrame, team: str) -> pd.DataFrame:
    return df[(df["homeTeam"] == team) | (df["awayTeam"] == team)]


# Function: _points_for
def _points_for(row, team: str) -> float:
    return float(row["homePoints"] if row["homeTeam"] == team else row["awayPoints"])


# Function: _points_allowed
def _points_allowed(row, team: str) -> float:
    return float(row["awayPoints"] if row["homeTeam"] == team else row["homePoints"])


# Function: _won
def _won(row, team: str) -> bool:
    return _points_for(row, team) > _points_allowed(row, team)


# Function: _opponent
def _opponent(row, team: str) -> str:
    return row["awayTeam"] if row["homeTeam"] == team else row["homeTeam"]


# Function: _team_win_pct
def _team_win_pct(df: pd.DataFrame, team: str) -> float:
    games = _team_games(df, team)
    if games.empty:
        return 0.5
    return float(games.apply(lambda row: _won(row, team), axis=1).mean())


# Function: _latest_elo
def _latest_elo(df: pd.DataFrame, team: str) -> float:
    games = _team_games(df, team)
    if games.empty:
        return 1500.0
    latest = games.iloc[-1]
    if latest["homeTeam"] == team:
        return float(latest["homePregameElo"]) if pd.notna(latest["homePregameElo"]) else 1500.0
    return float(latest["awayPregameElo"]) if pd.notna(latest["awayPregameElo"]) else 1500.0


# Function: _team_summary_maps
def _team_summary_maps(df: pd.DataFrame) -> dict[str, dict[str, float]]:
    teams = sorted(set(df["homeTeam"]).union(df["awayTeam"]))
    return {
        team: {
            "win_pct": _team_win_pct(df, team),
            "elo": _latest_elo(df, team),
            "conference": _latest_team_value(df, team, "homeConference", "awayConference"),
            "classification": _latest_team_value(df, team, "homeClassification", "awayClassification"),
            "offensive_efficiency": _latest_team_numeric_value(df, team, *OPTIONAL_TEAM_STATS["offensive_efficiency"]),
            "defensive_efficiency": _latest_team_numeric_value(df, team, *OPTIONAL_TEAM_STATS["defensive_efficiency"]),
            "pregame_elo_missing": _latest_team_numeric_value(
                df,
                team,
                ("home_pregame_elo_missing",),
                ("away_pregame_elo_missing",),
                default=1.0,
            ),
            "offensive_efficiency_missing": _latest_team_numeric_value(
                df,
                team,
                ("home_offensive_efficiency_missing",),
                ("away_offensive_efficiency_missing",),
                default=1.0,
            ),
            "defensive_efficiency_missing": _latest_team_numeric_value(
                df,
                team,
                ("home_defensive_efficiency_missing",),
                ("away_defensive_efficiency_missing",),
                default=1.0,
            ),
        }
        for team in teams
    }


# Function: _opponent_strength
def _opponent_strength(
    games: pd.DataFrame,
    team: str,
    team_summaries: dict[str, dict[str, float]],
) -> tuple[float, float]:
    opponents = games.apply(lambda row: _opponent(row, team), axis=1)
    if opponents.empty:
        return 0.5, 1500.0
    win_pcts = opponents.map(lambda opponent: team_summaries.get(opponent, {}).get("win_pct", 0.5))
    elos = opponents.map(lambda opponent: team_summaries.get(opponent, {}).get("elo", 1500.0))
    return float(win_pcts.mean()), float(elos.mean())


# Function: _latest_team_value
def _latest_team_value(df: pd.DataFrame, team: str, home_column: str, away_column: str):
    games = _team_games(df, team)
    if games.empty:
        return None
    latest = games.iloc[-1]
    value = latest[home_column] if latest["homeTeam"] == team else latest[away_column]
    return value if pd.notna(value) else None


# Function: _row_first_numeric
def _row_first_numeric(row, columns, default=0.0) -> float:
    for column in columns:
        if column in row.index and pd.notna(row[column]):
            return float(row[column])
    return default


# Function: _latest_team_numeric_value
def _latest_team_numeric_value(df: pd.DataFrame, team: str, home_columns, away_columns, default=0.0) -> float:
    games = _team_games(df, team)
    if games.empty:
        return default
    latest = games.iloc[-1]
    columns = home_columns if latest["homeTeam"] == team else away_columns
    return _row_first_numeric(latest, columns, default=default)


# Function: _latest_home_spread
def _latest_home_spread(games: pd.DataFrame) -> float:
    if games.empty:
        return 0.0
    return _row_first_numeric(games.iloc[-1], SPREAD_COLUMNS, default=0.0)


# Function: _latest_home_attendance
def _latest_home_attendance(games: pd.DataFrame) -> float:
    if games.empty:
        return 0.0
    return _row_first_numeric(games.iloc[-1], ("attendance",), default=0.0)


# Function: _latest_home_missing_flag
def _latest_home_missing_flag(games: pd.DataFrame, flag_column: str) -> int:
    if games.empty or flag_column not in games.columns:
        return 1
    return int(_row_first_numeric(games.iloc[-1], (flag_column,), default=1.0))


# Function: _same_latest_value
def _same_latest_value(df: pd.DataFrame, home_team: str, away_team: str, home_column: str, away_column: str) -> int:
    home_value = _latest_team_value(df, home_team, home_column, away_column)
    away_value = _latest_team_value(df, away_team, home_column, away_column)
    return int(bool(home_value and away_value and home_value == away_value))


# Function: _update_team_summary
def _update_team_summary(summaries: dict, row) -> None:
    for team, points, allowed, elo_column, conference_column, classification_column in (
        (row["homeTeam"], float(row["homePoints"]), float(row["awayPoints"]), "homePregameElo", "homeConference", "homeClassification"),
        (row["awayTeam"], float(row["awayPoints"]), float(row["homePoints"]), "awayPregameElo", "awayConference", "awayClassification"),
    ):
        summary = summaries.setdefault(
            team,
            {
                "games": 0,
                "wins": 0,
                "win_pct": 0.5,
                "elo": 1500.0,
                "conference": None,
                "classification": None,
                "offensive_efficiency": 0.0,
                "defensive_efficiency": 0.0,
                "pregame_elo_missing": 1.0,
                "offensive_efficiency_missing": 1.0,
                "defensive_efficiency_missing": 1.0,
            },
        )
        summary["games"] += 1
        summary["wins"] += int(points > allowed)
        summary["win_pct"] = summary["wins"] / summary["games"]
        summary["elo"] = float(row[elo_column]) if pd.notna(row[elo_column]) else 1500.0
        summary["conference"] = row[conference_column] if pd.notna(row[conference_column]) else None
        summary["classification"] = row[classification_column] if pd.notna(row[classification_column]) else None
        for stat_name, (home_columns, away_columns) in OPTIONAL_TEAM_STATS.items():
            columns = home_columns if team == row["homeTeam"] else away_columns
            summary[stat_name] = _row_first_numeric(row, columns, default=summary.get(stat_name, 0.0))
            flag_column = (
                f"home_{stat_name}_missing"
                if team == row["homeTeam"]
                else f"away_{stat_name}_missing"
            )
            summary[f"{stat_name}_missing"] = _row_first_numeric(
                row,
                (flag_column,),
                default=summary.get(f"{stat_name}_missing", 1.0),
            )
        elo_flag_column = "home_pregame_elo_missing" if team == row["homeTeam"] else "away_pregame_elo_missing"
        summary["pregame_elo_missing"] = _row_first_numeric(
            row,
            (elo_flag_column,),
            default=summary.get("pregame_elo_missing", 1.0),
        )


# Function: transform_college_football_features
def transform_college_football_features(
    df: pd.DataFrame,
    home_team: str,
    away_team: str,
    feature_cols=None,
    neutral_site=False,
    conference_game=False,
    team_summaries=None,
) -> pd.DataFrame:
    teams = set(df["homeTeam"]).union(df["awayTeam"])
    home_team = normalize_college_football_team_name(home_team, teams)
    away_team = normalize_college_football_team_name(away_team, teams)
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
    home_points_last5 = home_games.tail(5).apply(lambda row: _points_for(row, home_team), axis=1).mean()
    away_points_last5 = away_games.tail(5).apply(lambda row: _points_for(row, away_team), axis=1).mean()
    home_allowed_last5 = home_games.tail(5).apply(lambda row: _points_allowed(row, home_team), axis=1).mean()
    away_allowed_last5 = away_games.tail(5).apply(lambda row: _points_allowed(row, away_team), axis=1).mean()
    home_point_diff_last5 = home_points_last5 - home_allowed_last5
    away_point_diff_last5 = away_points_last5 - away_allowed_last5
    team_summaries = team_summaries or _team_summary_maps(df)
    home_summary = team_summaries.get(home_team, {})
    away_summary = team_summaries.get(away_team, {})
    home_elo = home_summary.get("elo", 1500.0)
    away_elo = away_summary.get("elo", 1500.0)
    home_pregame_elo_missing = home_summary.get("pregame_elo_missing", 1.0)
    away_pregame_elo_missing = away_summary.get("pregame_elo_missing", 1.0)
    home_offensive_efficiency = home_summary.get("offensive_efficiency", 0.0)
    away_offensive_efficiency = away_summary.get("offensive_efficiency", 0.0)
    home_offensive_efficiency_missing = home_summary.get("offensive_efficiency_missing", 1.0)
    away_offensive_efficiency_missing = away_summary.get("offensive_efficiency_missing", 1.0)
    home_defensive_efficiency = home_summary.get("defensive_efficiency", 0.0)
    away_defensive_efficiency = away_summary.get("defensive_efficiency", 0.0)
    home_defensive_efficiency_missing = home_summary.get("defensive_efficiency_missing", 1.0)
    away_defensive_efficiency_missing = away_summary.get("defensive_efficiency_missing", 1.0)

    features = {
        "home_points_last5": home_points_last5,
        "away_points_last5": away_points_last5,
        "home_allowed_last5": home_allowed_last5,
        "away_allowed_last5": away_allowed_last5,
        "home_point_diff_last5": home_point_diff_last5,
        "away_point_diff_last5": away_point_diff_last5,
        "point_diff_gap": home_point_diff_last5 - away_point_diff_last5,
        "home_win_pct_last10": home_games.apply(lambda row: _won(row, home_team), axis=1).mean(),
        "away_win_pct_last10": away_games.apply(lambda row: _won(row, away_team), axis=1).mean(),
        "home_rest_days": max(int((latest_date - home_last_date).days), 0),
        "away_rest_days": max(int((latest_date - away_last_date).days), 0),
        "home_elo": home_elo,
        "away_elo": away_elo,
        "elo_diff": home_elo - away_elo,
        "home_pregame_elo_missing": int(home_pregame_elo_missing),
        "away_pregame_elo_missing": int(away_pregame_elo_missing),
        "pregame_spread": _latest_home_spread(home_games),
        "home_spread_missing": _latest_home_missing_flag(home_games, "home_spread_missing"),
        "attendance": _latest_home_attendance(home_games),
        "attendance_missing": _latest_home_missing_flag(home_games, "attendance_missing"),
        "home_offensive_efficiency": home_offensive_efficiency,
        "away_offensive_efficiency": away_offensive_efficiency,
        "offensive_efficiency_diff": home_offensive_efficiency - away_offensive_efficiency,
        "home_offensive_efficiency_missing": int(home_offensive_efficiency_missing),
        "away_offensive_efficiency_missing": int(away_offensive_efficiency_missing),
        "home_defensive_efficiency": home_defensive_efficiency,
        "away_defensive_efficiency": away_defensive_efficiency,
        "defensive_efficiency_diff": home_defensive_efficiency - away_defensive_efficiency,
        "home_defensive_efficiency_missing": int(home_defensive_efficiency_missing),
        "away_defensive_efficiency_missing": int(away_defensive_efficiency_missing),
        "same_conference": int(bool(home_summary.get("conference") and away_summary.get("conference") and home_summary["conference"] == away_summary["conference"])),
        "same_classification": int(bool(home_summary.get("classification") and away_summary.get("classification") and home_summary["classification"] == away_summary["classification"])),
        "neutral_site": int(neutral_site),
        "conference_game": int(conference_game),
    }
    return pd.DataFrame([features])[feature_cols or FEATURE_COLS]


build_latest_features = transform_college_football_features


# Function: prepare_dataset
def prepare_dataset(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series, list[str]]:
    rows = []
    team_summaries = {}
    for idx, game in df.iterrows():
        prior = df.iloc[:idx]
        if len(prior) < 20:
            _update_team_summary(team_summaries, game)
            continue
        home_team = game["homeTeam"]
        away_team = game["awayTeam"]
        try:
            features = transform_college_football_features(
                prior,
                home_team,
                away_team,
                FEATURE_COLS,
                neutral_site=game["neutralSite"],
                conference_game=game["conferenceGame"],
                team_summaries=team_summaries,
            ).iloc[0].to_dict()
        except ValueError:
            _update_team_summary(team_summaries, game)
            continue
        features["home_win"] = int(float(game["homePoints"]) > float(game["awayPoints"]))
        rows.append(features)
        _update_team_summary(team_summaries, game)

    dataset = pd.DataFrame(rows)
    if dataset.empty:
        raise ValueError("No trainable college football rows could be built from the data.")
    return dataset[FEATURE_COLS], dataset["home_win"], FEATURE_COLS


# Function: split_time_holdout
def split_time_holdout(X: pd.DataFrame, y: pd.Series, test_size=0.2):
    split_at = max(1, int(len(X) * (1 - test_size)))
    return X.iloc[:split_at], X.iloc[split_at:], y.iloc[:split_at], y.iloc[split_at:]


# Function: build_team_stats
def build_team_stats(df: pd.DataFrame, teams: list[str]) -> list[dict]:
    stats = []
    available_teams = set(df["homeTeam"]).union(df["awayTeam"])
    for team in teams:
        team = normalize_college_football_team_name(team, available_teams)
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


# Function: build_team_rankings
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


# Function: train_xgboost_model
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


# Function: evaluate_model
def evaluate_model(model, X, y):
    preds = model.predict(X)
    probs = model.predict_proba(X)[:, 1]
    print(f"Accuracy: {accuracy_score(y, preds):.4f}")
    print(f"ROC-AUC : {roc_auc_score(y, probs):.4f}")
    print(f"LogLoss : {log_loss(y, probs):.4f}")
    print_confusion_matrix(y, preds)
    print_confidence_filtered_evaluation(y, probs)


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
        picks = int(mask.sum())
        if picks:
            accuracy = float(accuracy_score(y_values[mask], preds[mask]))
            avg_confidence = float(confidence[mask].mean())
        else:
            accuracy = float("nan")
            avg_confidence = float("nan")

        rows.append({
            "threshold": threshold,
            "picks": picks,
            "coverage": picks / len(y_values) if len(y_values) else 0.0,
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


# Function: save_model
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


# Function: parse_args
def parse_args():
    parser = argparse.ArgumentParser(description="Train the college football XGBoost model.")
    parser.add_argument("--refresh-data", action="store_true")
    parser.add_argument("--years", nargs="+", type=int, default=DEFAULT_YEARS)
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
        years=args.years,
        fbs_only=not args.all_divisions,
        source=args.source,
    )
    X, y, feature_cols = prepare_dataset(df)
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, shuffle=False)
    model = train_xgboost_model(X_train, y_train)
    evaluate_model(model, X_test, y_test)
    model = train_xgboost_model(X, y)
    save_model(model, feature_cols)
    print(f"Saved model to {XGBOOST_MODEL_PATH}")


if __name__ == "__main__":
    main()
