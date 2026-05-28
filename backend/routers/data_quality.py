from fastapi import APIRouter, HTTPException
import math
from numbers import Real

import pandas as pd

from data_quality.collage_football_quality import (
    CLEAN_DATA_PATH as COLLEGE_FOOTBALL_CLEAN_DATA_PATH,
    DATA_PATH as COLLEGE_FOOTBALL_DATA_PATH,
    clean_data as clean_college_football_data,
    data_check as check_college_football_data,
)
from data_quality.nba_data_quality import (
    CLEAN_DATA_PATH as NBA_CLEAN_DATA_PATH,
    DATA_PATH as NBA_DATA_PATH,
    clean_data as clean_nba_data,
    data_check as check_nba_data,
)


router = APIRouter(prefix="/api/data-quality", tags=["data-quality"])

SPORT_CONFIG = {
    "nba": {
        "label": "NBA",
        "data_path": NBA_DATA_PATH,
        "clean_data_path": NBA_CLEAN_DATA_PATH,
        "check": check_nba_data,
        "clean": clean_nba_data,
    },
    "college-football": {
        "label": "College Football",
        "data_path": COLLEGE_FOOTBALL_DATA_PATH,
        "clean_data_path": COLLEGE_FOOTBALL_CLEAN_DATA_PATH,
        "check": check_college_football_data,
        "clean": clean_college_football_data,
    },
}

SPORT_ALIASES = {
    "nba": "nba",
    "college-football": "college-football",
    "college_football": "college-football",
    "collage-football": "college-football",
    "collage_football": "college-football",
}


# Function: _json_safe
def _json_safe(value):
    if value is None:
        return None

    if isinstance(value, Real):
        if not math.isfinite(value):
            return None
        return value

    missing = pd.isna(value)
    if isinstance(missing, bool) and missing:
        return None

    if hasattr(value, "isoformat"):
        return value.isoformat()

    return value


# Function: _records
def _records(df):
    return [
        {str(column): _json_safe(value) for column, value in row.items()}
        for row in df.to_dict(orient="records")
    ]


# Function: _series_to_dict
def _series_to_dict(series):
    return {str(key): _json_safe(value) for key, value in series.to_dict().items()}


# Function: _describe_to_dict
def _describe_to_dict(df):
    summary = df.describe().reset_index().rename(columns={"index": "stat"})
    return _records(summary)


# Function: get_data_quality
@router.get("/{sport}")
def get_data_quality(sport: str):
    sport_key = SPORT_ALIASES.get(sport)
    config = SPORT_CONFIG.get(sport_key)
    if not config:
        raise HTTPException(status_code=404, detail="Unknown sport.")

    checked_df = config["check"](verbose=False)
    cleaned_df, cleaning_report = config["clean"](verbose=False, return_report=True)

    return {
        "sport": sport_key,
        "label": config["label"],
        "data_path": str(config["data_path"]),
        "clean_data_path": str(config["clean_data_path"]),
        "check": {
            "shape": list(checked_df.shape),
            "data_types": {column: str(dtype) for column, dtype in checked_df.dtypes.items()},
            "missing_values": _series_to_dict(checked_df.isnull().sum()),
            "summary": _describe_to_dict(checked_df),
            "preview": _records(checked_df.head(5)),
        },
        "clean": {
            **cleaning_report,
            "shape": list(cleaned_df.shape),
            "data_types": {column: str(dtype) for column, dtype in cleaned_df.dtypes.items()},
            "missing_values_after": _series_to_dict(cleaned_df.isnull().sum()),
            "summary": _describe_to_dict(cleaned_df),
            "preview": _records(cleaned_df.head(5)),
            "data": _records(cleaned_df),
        },
    }
