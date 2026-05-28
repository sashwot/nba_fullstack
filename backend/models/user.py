from sqlalchemy import Column, Integer, String, Boolean, DateTime
from sqlalchemy.orm import relationship
from datetime import datetime
from core.database import Base

class User(Base):
    __tablename__ = "users"

    id         = Column(Integer, primary_key=True, index=True)
    email      = Column(String(255), unique=True, index=True, nullable=False)
    username   = Column(String(100), unique=True, index=True, nullable=False)
    hashed_pw  = Column(String(255), nullable=False)
    is_active  = Column(Boolean, default=True)
    is_admin   = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    predictions = relationship("Prediction", back_populates="user")
    owned_watch_parties = relationship("WatchParty", back_populates="owner", foreign_keys="WatchParty.owner_id")
    watch_parties = relationship("WatchParty", secondary="watch_party_members", back_populates="members")
    watch_messages = relationship("WatchMessage", back_populates="user")

    # Function: name
    @property
    def name(self) -> str:
        return self.username

    # Function: avatar_color
    @property
    def avatar_color(self) -> str:
        colors = ["#E24B4A", "#185FA5", "#1D9E75", "#534AB7", "#854F0B", "#993556", "#3B6D11", "#BA7517"]
        return colors[self.id % len(colors)] if self.id else colors[0]
