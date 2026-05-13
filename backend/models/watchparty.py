import enum

from sqlalchemy import Column, DateTime, Enum, ForeignKey, Integer, String, Table, Text
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from core.database import Base


watch_party_members = Table(
    "watch_party_members",
    Base.metadata,
    Column("party_id", Integer, ForeignKey("watch_parties.id", ondelete="CASCADE"), primary_key=True),
    Column("user_id", Integer, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
)


class Platform(str, enum.Enum):
    youtube = "youtube"
    roku = "roku"
    prime = "prime"


class Sport(str, enum.Enum):
    basketball = "basketball"
    football = "football"
    baseball = "baseball"
    mma = "mma"
    soccer = "soccer"
    golf = "golf"
    other = "other"


class WatchParty(Base):
    __tablename__ = "watch_parties"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(200), nullable=False)
    sport = Column(Enum(Sport), default=Sport.basketball, nullable=False)
    platform = Column(Enum(Platform), nullable=False)
    invite_code = Column(String(20), unique=True, index=True, nullable=False)
    owner_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    owner = relationship("User", back_populates="owned_watch_parties", foreign_keys=[owner_id])
    members = relationship("User", secondary=watch_party_members, back_populates="watch_parties")
    messages = relationship("WatchMessage", back_populates="party", cascade="all, delete-orphan")


class WatchMessage(Base):
    __tablename__ = "watch_messages"

    id = Column(Integer, primary_key=True, index=True)
    content = Column(Text, nullable=False)
    party_id = Column(Integer, ForeignKey("watch_parties.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    party = relationship("WatchParty", back_populates="messages")
    user = relationship("User", back_populates="watch_messages")
