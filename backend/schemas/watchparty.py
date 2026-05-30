from datetime import datetime
from typing import List

from pydantic import BaseModel, EmailStr

from models.watchparty import Platform, Sport


class WatchUserOut(BaseModel):
    id: int
    email: EmailStr
    username: str
    name: str
    avatar_color: str
    created_at: datetime

    class Config:
        from_attributes = True


class PartyCreate(BaseModel):
    name: str
    sport: Sport = Sport.basketball
    platform: Platform


class PartyOut(BaseModel):
    id: int
    name: str
    sport: Sport
    platform: Platform
    invite_code: str
    owner_id: int
    created_at: datetime
    members: List[WatchUserOut] = []

    class Config:
        from_attributes = True


class PartyInviteOut(BaseModel):
    id: int
    name: str
    sport: Sport
    platform: Platform
    invite_code: str
    owner_id: int
    host_name: str

    class Config:
        from_attributes = True


class JoinParty(BaseModel):
    invite_code: str


class MessageCreate(BaseModel):
    content: str


class MessageOut(BaseModel):
    id: int
    content: str
    party_id: int
    user_id: int
    created_at: datetime
    user: WatchUserOut

    class Config:
        from_attributes = True
