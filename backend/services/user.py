from datetime import datetime, timezone
from typing import List

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session
from fastapi import HTTPException
from models.user import User, UserSession, Log
from models.resume import Resume
from schemas import UserProfileResponse, UpdateProfileRequest, ProfessionalBioUpdate, \
    UserSessionResponse
from db.database import pwd_context
import logging

from services.redis_cache_service import cache_service

logger = logging.getLogger(__name__)


def update_profile(db: Session, user_id: int, update_data: UpdateProfileRequest) -> UserProfileResponse:
    """Update user profile data."""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    for key, value in update_data.dict(exclude_unset=True).items():
        if key == "email" and value != user.email:
            existing_user = db.query(User).filter(User.email == value, User.id != user_id).first()
            if existing_user:
                raise HTTPException(status_code=400, detail="Email already taken")
        setattr(user, key, value)

    db.add(Log(
        user_id=user.id,
        action="update_profile",
        source="user_action",
        details=f"User {user_id} updated profile"
    ))
    db.commit()
    db.refresh(user)
    logger.info(f"User {user_id} updated profile")
    return UserProfileResponse.model_validate(user)


def update_professional_bio(db: Session, user_id: int, update_data: ProfessionalBioUpdate) -> UserProfileResponse:
    """Update user professional biography."""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    for key, value in update_data.dict(exclude_unset=True).items():
        setattr(user, key, value)

    db.add(Log(
        user_id=user.id,
        action="update_professional_bio",
        source="user_action",
        details=f"User {user_id} updated professional biography"
    ))
    db.commit()
    db.refresh(user)
    logger.info(f"User {user_id} updated professional bio")
    return UserProfileResponse.model_validate(user)


def reset_professional_bio(db: Session, user_id: int, current_password: str) -> UserProfileResponse:
    """Reset user professional biography fields."""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if user.password is None or not pwd_context.verify(current_password, user.password):
        raise HTTPException(status_code=401, detail="Incorrect password")

    user.professional_summary = None
    user.current_role = None
    user.years_of_experience = None
    user.skills = None
    user.career_objectives = None

    db.add(Log(
        user_id=user.id,
        action="reset_professional_bio",
        source="user_action",
        details=f"User {user_id} reset professional biography"
    ))
    db.commit()
    db.refresh(user)
    logger.info(f"User {user_id} reset professional bio")
    return UserProfileResponse.model_validate(user)


def reset_data(db: Session, user_id: int, current_password: str) -> UserProfileResponse:
    """Reset user profile, biography, and delete all resumes."""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if user.password is None or not pwd_context.verify(current_password, user.password):
        raise HTTPException(status_code=401, detail="Incorrect password")

    # Сброс профиля
    user.first_name = None
    user.last_name = None
    user.middle_name = None
    user.phone = None
    user.location = None
    user.about = None
    # Сброс биографии
    user.professional_summary = None
    user.current_role = None
    user.years_of_experience = None
    user.skills = None
    user.career_objectives = None
    # Удаление всех резюме
    db.query(Resume).filter(Resume.user_id == user_id).delete()

    db.add(Log(
        user_id=user.id,
        action="reset_data",
        source="user_action",
        details=f"User {user_id} reset all profile data and deleted resumes"
    ))
    db.commit()
    db.refresh(user)
    logger.info(f"User {user_id} reset all data and deleted resumes")
    return UserProfileResponse.model_validate(user)


def delete_account(db: Session, user_id: int, current_password: str) -> dict:
    """Deactivate user account and reset all data."""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if user.password is None or not pwd_context.verify(current_password, user.password):
        raise HTTPException(status_code=401, detail="Incorrect password")

    user.is_active = False
    reset_data(db, user_id, current_password)

    db.add(Log(
        user_id=user.id,
        action="delete_account",
        source="user_action",
        details=f"User {user_id} deactivated account"
    ))
    db.commit()
    logger.info(f"User {user_id} deactivated account")
    return {"message": "Account deleted successfully"}


def get_active_sessions(db: Session, user_id: int) -> List[UserSessionResponse]:
    """Retrieve active sessions for the user."""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    sessions = db.query(UserSession).filter(UserSession.user_id == user_id).all()
    db.add(Log(
        user_id=user.id,
        action="get_active_sessions",
        source="user_action",
        details=f"User {user_id} retrieved active sessions"
    ))
    db.commit()
    logger.info(f"User {user_id} retrieved active sessions")
    return [UserSessionResponse.model_validate(session) for session in sessions]


def terminate_session(db: Session, user_id: int, session_id: str) -> dict:
    """Terminate a specific user session."""
    session = db.query(UserSession).filter(
        UserSession.user_id == user_id,
        UserSession.session_id == session_id
    ).first()

    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    if not session.is_active:
        return {"message": "Session already terminated"}

    session.is_active = False
    session.last_activity = datetime.now(timezone.utc)

    cache_service.deactivate_session(session_id)

    db.add(Log(
        user_id=user_id,
        action="terminate_session",
        source="user_action",
        details=f"User {user_id} terminated session {session_id}"
    ))
    db.commit()

    logger.info(f"User {user_id} terminated session {session_id}")
    return {"message": "Session terminated successfully"}


def terminate_all_sessions(db: Session, user_id: int) -> dict:
    """Terminate all user sessions."""
    sessions = db.query(UserSession).filter(
        UserSession.user_id == user_id,
        UserSession.is_active == True
    ).all()

    if not sessions:
        return {"message": "No active sessions to terminate"}

    db.query(UserSession).filter(
        UserSession.user_id == user_id,
        UserSession.is_active == True
    ).update({"is_active": False, "last_activity": datetime.now(timezone.utc)})

    for session in sessions:
        cache_service.deactivate_session(session.session_id)

    db.add(Log(
        user_id=user_id,
        action="terminate_all_sessions",
        source="user_action",
        details=f"User {user_id} terminated {len(sessions)} session(s)"
    ))
    db.commit()

    logger.info(f"User {user_id} terminated {len(sessions)} session(s)")
    return {"message": f"All {len(sessions)} active sessions terminated successfully"}


async def load_bio_from_resume(db: AsyncSession, user: User, resume: Resume) -> None:
    """Load professional biography from the user's resume if not already set."""
    if not user.professional_summary:
        user.professional_summary = resume.data.get("personalInfo", {}).get("about")
        user.current_role = resume.data.get("personalInfo", {}).get("position")
        user.years_of_experience = int(resume.data.get("personalInfo", {}).get("experience") or 0)
        user.skills = [skill["name"] for skill in resume.data.get("skills", {}).get("items", [])]
        user.career_objectives = None  #TODO пока нет явного поля которое могли бы сюда передать

        db.add(Log(
            user_id=user.id,
            action="load_bio_from_resume",
            source="system",
            details=f"User {user.id} loaded biography from resume {resume.id}"
        ))
        await db.flush()
        logger.info(f"User {user.id} loaded biography from resume {resume.id}")
