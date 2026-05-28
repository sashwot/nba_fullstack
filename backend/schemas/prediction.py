from pydantic import BaseModel, ConfigDict, field_validator
from datetime import datetime
from typing import Any, Literal, Optional

class PredictionRequest(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    home_team       : str
    away_team       : str
    sport           : Literal["nba", "college_football"] = "nba"
    model_type      : Literal["xgboost", "combined"] = "xgboost"
    neutral_site    : bool = False
    conference_game : bool = False
    NET_RTG_DIFF    : float = 0.0
    WIN_PCT_DIFF    : float = 0.0
    FG_PCT_DIFF     : float = 0.0
    FG3_PCT_DIFF    : float = 0.0
    PTS_DIFF        : float = 0.0
    AST_DIFF        : float = 0.0
    REB_DIFF        : float = 0.0
    TOV_DIFF        : float = 0.0
    STL_DIFF        : float = 0.0
    HOME_ADV        : float = 1.0
    REST_DAYS       : int   = 2
    IS_BACK_TO_BACK : int   = 0
    HOME_NET_RTG    : float = 0.0
    AWAY_NET_RTG    : float = 0.0
    HOME_WIN_PCT    : float = 0.0
    AWAY_WIN_PCT    : float = 0.0
    HOME_FG_PCT     : float = 0.0
    HOME_FG3_PCT    : float = 0.0
    HOME_AST        : float = 0.0
    HOME_REB        : float = 0.0
    HOME_TOV        : float = 0.0
    HOME_STL        : float = 0.0
    AWAY_FG_PCT     : float = 0.0
    AWAY_FG3_PCT    : float = 0.0
    AWAY_AST        : float = 0.0
    AWAY_REB        : float = 0.0
    AWAY_TOV        : float = 0.0
    AWAY_STL        : float = 0.0

    # Function: win_pct_range
    @field_validator('HOME_WIN_PCT', 'AWAY_WIN_PCT')
    @classmethod
    def win_pct_range(cls, v):
        if not 0.0 <= v <= 1.0:
            raise ValueError('Win percentage must be between 0 and 1')
        return v

class PredictionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True, protected_namespaces=())

    id                   : Optional[int] = None
    home_team            : str
    away_team            : str
    home_win_probability : float
    away_win_probability : float
    predicted_winner     : str
    confidence           : str
    model_version        : str
    team_stats           : Optional[list[dict[str, Any]]] = None
    team_rankings        : Optional[list[dict[str, Any]]] = None
    created_at           : Optional[datetime] = None

class PredictionHistory(BaseModel):
    predictions : list[PredictionResponse]
    total       : int
    page        : int
    per_page    : int
