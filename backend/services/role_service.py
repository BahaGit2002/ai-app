from sqlalchemy.orm import Session
from fastapi import Request

from models.user import UserSession
from auth.jwt import generate_token_pair
from services.redis_cache_service import cache_service
from celery_app import push_new_token_task
from services.session_service import create_session


def on_role_change(db: Session, user_id: int, new_role: str, request: Request):
    session = db.query(UserSession).filter_by(user_id=user_id).first()
    if not session:
        create_session(db, user_id, request)

    access_token, refresh_token = generate_token_pair(
        user_id=user_id,
        role=new_role,
        session_id=session.session_id
    )

    cache_service.set_pending_token(user_id, access_token, refresh_token)
    push_new_token_task.delay(user_id, access_token, refresh_token)

    return True
