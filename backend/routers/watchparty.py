import random
import secrets
import string
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect, status
from jose import JWTError, jwt
from sqlalchemy.orm import Session

from core.config import get_settings
from core.auth import get_current_user
from core.database import SessionLocal, get_db
from models.user import User
from models.watchparty import WatchMessage, WatchParty
from schemas.watchparty import JoinParty, MessageCreate, MessageOut, PartyCreate, PartyInviteOut, PartyOut, WatchUserOut

router = APIRouter(prefix="/api/parties", tags=["watchparty"])
settings = get_settings()
screen_rooms: Dict[int, Dict[str, WebSocket]] = {}


# Function: _gen_invite_code
def _gen_invite_code(prefix: str = "") -> str:
    tag = "".join(ch for ch in prefix.upper() if ch.isalnum())[:3] or "WP"
    suffix = "".join(random.choices(string.digits, k=4))
    return f"{tag}-{suffix}"


# Function: _get_party_or_404
def _get_party_or_404(db: Session, party_id: int) -> WatchParty:
    party = db.query(WatchParty).filter(WatchParty.id == party_id).first()
    if not party:
        raise HTTPException(status_code=404, detail="Party not found")
    return party


# Function: _require_member
def _require_member(party: WatchParty, user: User) -> None:
    if user.id != party.owner_id and all(member.id != user.id for member in party.members):
        raise HTTPException(status_code=403, detail="Join this party before opening it")


# Function: _party_invite_out
def _party_invite_out(party: WatchParty) -> PartyInviteOut:
    return PartyInviteOut(
        id=party.id,
        name=party.name,
        sport=party.sport,
        platform=party.platform,
        invite_code=party.invite_code,
        owner_id=party.owner_id,
        host_name=party.owner.name or party.owner.username,
    )


# Function: create_party
@router.post("", response_model=PartyOut, status_code=status.HTTP_201_CREATED)
def create_party(
    payload: PartyCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    code = _gen_invite_code(payload.name)
    while db.query(WatchParty).filter(WatchParty.invite_code == code).first():
        code = _gen_invite_code(payload.name)

    party = WatchParty(
        name=payload.name,
        sport=payload.sport,
        platform=payload.platform,
        invite_code=code,
        owner_id=current_user.id,
    )
    db.add(party)
    db.flush()
    party.members.append(current_user)
    db.commit()
    db.refresh(party)
    return party


# Function: list_my_parties
@router.get("", response_model=List[PartyOut])
def list_my_parties(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.id == current_user.id).first()
    return user.watch_parties if user else []


# Function: join_party
@router.post("/join", response_model=PartyOut)
def join_party(
    payload: JoinParty,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    party = db.query(WatchParty).filter(WatchParty.invite_code == payload.invite_code.upper()).first()
    if not party:
        raise HTTPException(status_code=404, detail="Invalid invite code")
    if all(member.id != current_user.id for member in party.members):
        party.members.append(current_user)
        db.commit()
        db.refresh(party)
    return party


# Function: get_invite_party
@router.get("/invite/{invite_code}", response_model=PartyInviteOut)
def get_invite_party(invite_code: str, db: Session = Depends(get_db)):
    party = db.query(WatchParty).filter(WatchParty.invite_code == invite_code.upper()).first()
    if not party:
        raise HTTPException(status_code=404, detail="Invalid invite code")
    return _party_invite_out(party)


# Function: get_party
@router.get("/{party_id}", response_model=PartyOut)
def get_party(
    party_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    party = _get_party_or_404(db, party_id)
    _require_member(party, current_user)
    return party


# Function: delete_party
@router.delete("/{party_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_party(
    party_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    party = _get_party_or_404(db, party_id)
    if party.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Only the host can delete this party")
    db.delete(party)
    db.commit()


# Function: send_message
@router.post("/{party_id}/messages", response_model=MessageOut, status_code=status.HTTP_201_CREATED)
def send_message(
    party_id: int,
    payload: MessageCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    party = _get_party_or_404(db, party_id)
    _require_member(party, current_user)
    content = payload.content.strip()
    if not content:
        raise HTTPException(status_code=400, detail="Message cannot be empty")

    msg = WatchMessage(party_id=party.id, user_id=current_user.id, content=content)
    db.add(msg)
    db.commit()
    db.refresh(msg)
    return msg


# Function: get_messages
@router.get("/{party_id}/messages", response_model=List[MessageOut])
def get_messages(
    party_id: int,
    limit: int = 50,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    party = _get_party_or_404(db, party_id)
    _require_member(party, current_user)
    return (
        db.query(WatchMessage)
        .filter(WatchMessage.party_id == party.id)
        .order_by(WatchMessage.created_at.asc())
        .limit(min(limit, 100))
        .all()
    )


# Function: get_members
@router.get("/{party_id}/members", response_model=List[WatchUserOut])
def get_members(
    party_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    party = _get_party_or_404(db, party_id)
    _require_member(party, current_user)
    return party.members


# Function: _user_from_token
def _user_from_token(token: str, db: Session) -> User | None:
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        email = payload.get("sub")
    except JWTError:
        return None
    if not email:
        return None
    return db.query(User).filter(User.email == email).first()


# Function: screen_signal
@router.websocket("/{party_id}/screen")
async def screen_signal(websocket: WebSocket, party_id: int, token: str = ""):
    db = SessionLocal()
    user = _user_from_token(token, db)
    party = db.query(WatchParty).filter(WatchParty.id == party_id).first()
    if not user or not party:
        await websocket.close(code=1008)
        db.close()
        return
    try:
        _require_member(party, user)
    except HTTPException:
        await websocket.close(code=1008)
        db.close()
        return

    await websocket.accept()
    room = screen_rooms.setdefault(party_id, {})
    user_key = str(user.id)
    room[user_key] = websocket
    peer_ids = [int(peer_id) if peer_id.isdigit() else peer_id for peer_id in room.keys() if peer_id != user_key]
    await websocket.send_json({"type": "peer-list", "peers": peer_ids, "hostId": party.owner_id})
    for peer_key, peer_ws in list(room.items()):
        if peer_key != user_key:
            await peer_ws.send_json({"type": "peer-joined", "peerId": user.id, "hostId": party.owner_id})

    try:
        while True:
            message = await websocket.receive_json()
            message["from"] = user.id
            target = message.get("target")
            if target:
                target_ws = room.get(str(target))
                if target_ws:
                    await target_ws.send_json(message)
            else:
                for peer_key, peer_ws in list(room.items()):
                    if peer_key != user_key:
                        await peer_ws.send_json(message)
    except WebSocketDisconnect:
        pass
    finally:
        current_room = screen_rooms.get(party_id, {})
        current_room.pop(user_key, None)
        for peer_ws in list(current_room.values()):
            await peer_ws.send_json({"type": "peer-left", "peerId": user.id})
        if not current_room:
            screen_rooms.pop(party_id, None)
        db.close()


# Function: invite_screen_signal
@router.websocket("/invite/{invite_code}/screen")
async def invite_screen_signal(websocket: WebSocket, invite_code: str):
    db = SessionLocal()
    party = db.query(WatchParty).filter(WatchParty.invite_code == invite_code.upper()).first()
    if not party:
        await websocket.close(code=1008)
        db.close()
        return

    await websocket.accept()
    room = screen_rooms.setdefault(party.id, {})
    guest_id = f"guest-{secrets.token_urlsafe(8)}"
    room[guest_id] = websocket
    host_ws = room.get(str(party.owner_id))
    await websocket.send_json({
        "type": "peer-list",
        "peers": [party.owner_id] if host_ws else [],
        "hostId": party.owner_id,
        "guestId": guest_id,
    })
    if host_ws:
        await host_ws.send_json({"type": "peer-joined", "peerId": guest_id, "hostId": party.owner_id})

    try:
        while True:
            message: Dict[str, Any] = await websocket.receive_json()
            if message.get("type") not in {"answer", "ice"}:
                continue
            if str(message.get("target")) != str(party.owner_id):
                continue
            message["from"] = guest_id
            host_ws = room.get(str(party.owner_id))
            if host_ws:
                await host_ws.send_json(message)
    except WebSocketDisconnect:
        pass
    finally:
        current_room = screen_rooms.get(party.id, {})
        current_room.pop(guest_id, None)
        host_ws = current_room.get(str(party.owner_id))
        if host_ws:
            await host_ws.send_json({"type": "peer-left", "peerId": guest_id})
        if not current_room:
            screen_rooms.pop(party.id, None)
        db.close()
