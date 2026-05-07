from pydantic import BaseModel, field_validator
from datetime import datetime
from typing import Optional

class PredictionRequest(BaseModel):
    home_team       : str
    away_team       : str
    NET_RTG_DIFF    : float
    WIN_PCT_DIFF    : float
    FG_PCT_DIFF     : float
    FG3_PCT_DIFF    : float
    PTS_DIFF        : float
    AST_DIFF        : float
    REB_DIFF        : float
    TOV_DIFF        : float
    STL_DIFF        : float
    HOME_ADV        : float = 1.0
    REST_DAYS       : int   = 2
    IS_BACK_TO_BACK : int   = 0
    HOME_NET_RTG    : float
    AWAY_NET_RTG    : float
    HOME_WIN_PCT    : float
    AWAY_WIN_PCT    : float
    HOME_FG_PCT     : float
    HOME_FG3_PCT    : float
    HOME_AST        : float
    HOME_REB        : float
    HOME_TOV        : float
    HOME_STL        : float
    AWAY_FG_PCT     : float
    AWAY_FG3_PCT    : float
    AWAY_AST        : float
    AWAY_REB        : float
    AWAY_TOV        : float
    AWAY_STL        : float

    @field_validator('HOME_WIN_PCT', 'AWAY_WIN_PCT')
    @classmethod
    def win_pct_range(cls, v):
        if not 0.0 <= v <= 1.0:
            raise ValueError('Win percentage must be between 0 and 1')
        return v

class PredictionResponse(BaseModel):
    id                   : Optional[int] = None
    home_team            : str
    away_team            : str
    home_win_probability : float
    away_win_probability : float
    predicted_winner     : str
    confidence           : str
    model_version        : str
    created_at           : Optional[datetime] = None

    class Config:
        from_attributes = True

class PredictionHistory(BaseModel):
    predictions : list[PredictionResponse]
    total       : int
    page        : int
    per_page    : int
