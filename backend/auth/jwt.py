import hashlib
from datetime import datetime, timedelta, timezone
from jose import jwt
from core.config import Config


def generate_token(
    user_id: int, token_type: str, extra_claims: dict = None,
    expires: timedelta = None
) -> str:
    if expires is None:
        expires = timedelta(
            hours=Config.ACCESS_TOKEN_TIME if token_type == "access" else Config.REFRESH_TOKEN_TIME
        )

    payload = {
        "sub": str(user_id),
        "type": token_type,
        "exp": datetime.now(timezone.utc) + expires
    }
    if extra_claims:
        payload.update(extra_claims)
    return jwt.encode(payload, Config.SECRET_KEY, algorithm="HS256")


def generate_token_pair(user_id: int, role: str, session_id: str):
    access_token = generate_token(
        user_id, "access", {"role": role, "session_id": session_id}
    )
    refresh_token = generate_token(
        user_id, "refresh", {"role": role, "session_id": session_id}
    )
    return access_token, refresh_token


def hash_refresh_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()
