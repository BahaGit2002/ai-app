from datetime import datetime
from typing import Optional

from fastapi import Request, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from jose import JWTError, jwt

from core.config import Config
from db.database import get_db
from models.user import User, Log, UserSession
from services.redis_cache_service import cache_service

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/login", auto_error=False)

CREDENTIALS_EXCEPTION = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Could not validate credentials",
    headers={"WWW-Authenticate": "Bearer"},
)


def get_current_user(
    request: Request,
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> Optional[User]:
    try:
        payload = jwt.decode(token, Config.SECRET_KEY, algorithms=["HS256"])
        user_id = payload.get("sub")
        session_id = payload.get("session_id")

        if not user_id or not session_id:
            raise CREDENTIALS_EXCEPTION

        user_id = int(user_id)
        user = db.query(User).get(user_id)
        if not user:
            raise CREDENTIALS_EXCEPTION

        session_data = cache_service.get_session(session_id)
        if session_data and session_data["is_active"]:
            request.state.user = user
            request.state.session_id = session_id

            cache_service.redis.hset(f"session:{session_id}", "last_activity", datetime.utcnow().isoformat())

            log = Log(user_id=user_id, action="token_validation", source="system", details="Validated via Redis")
            db.add(log)
            db.commit()

            return user

        session = (
            db.query(UserSession)
            .filter_by(user_id=user_id, session_id=session_id)
            .first()
        )
        if not session or not session.is_active:
            raise HTTPException(status_code=401, detail="Session expired or revoked")

        cache_service.set_session(session_id, {
            "user_id": user_id,
            "refresh_token": session.refresh_token,
            "is_active": True,
            "device_info": session.device_info or ""
        })

        session.last_activity = datetime.utcnow()
        db.commit()

        log = Log(user_id=user_id, action="token_validation", source="system", details="Validated via DB fallback")
        db.add(log)
        db.commit()

        request.state.user = user
        request.state.session_id = session_id

        return user

    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except Exception:
        return None
