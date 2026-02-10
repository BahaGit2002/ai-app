from datetime import datetime, timezone

from jose import JWTError, jwt
from sqlalchemy.orm import Session
from fastapi import Request, HTTPException

from auth.jwt import hash_refresh_token
from core.config import Config
from models.user import UserSession, Log
from services.redis_cache_service import cache_service


def create_session(
    db: Session, session_id: str, user_id: int, refresh_token: str,
    request: Request
) -> UserSession:
    device_info = request.headers.get("user-agent", "unknown")

    session = UserSession(
        user_id=user_id,
        session_id=session_id,
        refresh_token=refresh_token,
        device_info=device_info
    )
    db.add(session)
    db.commit()
    db.refresh(session)

    cache_service.set_session(session_id, {
        "user_id": user_id,
        "refresh_token": hash_refresh_token(refresh_token),
        "is_active": True,
        "device_info": device_info,
    })

    return session


def deactivate_session(db: Session, user_id: int, session_id: str) -> bool:
    session = (
        db.query(UserSession)
        .filter_by(user_id=user_id, session_id=session_id, is_active=True)
        .first()
    )
    if not session:
        return False

    session.is_active = False
    session.last_activity = datetime.utcnow()
    db.commit()

    cache_service.deactivate_session(session_id)

    log = Log(
        user_id=user_id,
        action="logout",
        source="user",
        details=f"Session {session_id} deactivated"
    )
    db.add(log)
    db.commit()

    return True


def validate_refresh_token(refresh_token: str) -> dict:
    try:
        payload = jwt.decode(refresh_token, Config.SECRET_KEY, algorithms=["HS256"])
        if payload.get("type") != "refresh":
            raise HTTPException(401, "Invalid token type")
        return {
            "user_id": int(payload["sub"]),
            "session_id": payload["session_id"],
            "role": payload["role"]
        }
    except JWTError:
        raise HTTPException(401, "Invalid refresh token")


def get_active_session(
    db: Session,
    session_id: str,
    user_id: int,
    refresh_token: str
) -> dict:
    hashed = hash_refresh_token(refresh_token)

    cached = cache_service.get_session(session_id)

    if (cached
            and cached.get("is_active")
            and int(cached.get("user_id", 0)) == user_id
            and cached.get("refresh_token") == hashed):

        now = datetime.now(timezone.utc)
        cache_service.redis.hset(
            f"session:{session_id}",
            mapping={
                "last_activity": now.isoformat(),
            }
        )
        cache_service.redis.expire(f"session:{session_id}", 60 * 60 * 24 * 30)

        cached["last_activity"] = now.isoformat()
        return cached

    session = db.query(UserSession).filter(
        UserSession.session_id == session_id,
        UserSession.user_id == user_id,
        UserSession.is_active.is_(True)
    ).first()

    if not session or session.refresh_token != hashed:
        cache_service.deactivate_session(session_id)
        raise HTTPException(401, "Invalid refresh token")

    now = datetime.now(timezone.utc)
    cache_data = {
        "user_id": user_id,
        "refresh_token": hashed,
        "is_active": True,
        "device_info": session.device_info or "unknown",
        "last_activity": now.isoformat(),
    }
    cache_service.set_session(session_id, cache_data)

    return cache_data
