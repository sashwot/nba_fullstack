from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, JSON
from sqlalchemy.orm import relationship
from datetime import datetime
from core.database import Base

class Prediction(Base):
    __tablename__ = "predictions"

    id                   = Column(Integer, primary_key=True, index=True)
    user_id              = Column(Integer, ForeignKey("users.id"), nullable=False)
    home_team            = Column(String(100), nullable=False)
    away_team            = Column(String(100), nullable=False)
    home_win_probability = Column(Float, nullable=False)
    away_win_probability = Column(Float, nullable=False)
    predicted_winner     = Column(String(100), nullable=False)
    confidence           = Column(String(20), nullable=False)
    input_features       = Column(JSON, nullable=True)
    model_version        = Column(String(20), default="1.0.0")
    created_at           = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="predictions")
