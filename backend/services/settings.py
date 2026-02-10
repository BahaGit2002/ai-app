from sqlalchemy.orm import Session
from fastapi import HTTPException
from models.settings import Settings
from models.user import Log
from core.config import Config
from schemas import SettingsUpdate
import logging

logger = logging.getLogger(__name__)


def get_settings(db: Session) -> Settings:
    """Retrieve application settings from the database."""
    settings = db.query(Settings).first()
    if not settings:
        settings = initialize_settings(db)
        logger.info("Settings initialized from Config")
    return settings


def initialize_settings(db: Session) -> Settings:
    """Initialize settings in the database from Config if not present."""
    try:
        settings = Settings(
            app_name=Config.APP_NAME,
            initial_tokens=Config.INITIAL_TOKENS,
            default_resume_title=Config.DEFAULT_RESUME_TITLE,
            default_resume_content=Config.DEFAULT_RESUME_CONTENT,
            google_auth_key=f"{Config.GOOGLE_CLIENT_ID} {Config.GOOGLE_CLIENT_SECRET}" if Config.is_google_configured() else None
        )
        db.add(settings)
        db.commit()
        db.refresh(settings)
        logger.info("Settings successfully initialized in database")
        return settings
    except Exception as e:
        logger.error(f"Failed to initialize settings: {str(e)}")
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to initialize settings: {str(e)}")


def reset_settings_fields(db: Session, fields: list[str], admin_id: int) -> Settings:
    """Reset specified settings fields to values from Config."""
    settings = db.query(Settings).first()
    if not settings:
        settings = initialize_settings(db)

    field_mapping = {
        "app_name": Config.APP_NAME,
        "initial_tokens": Config.INITIAL_TOKENS,
        "max_resume_size": Config.MAX_RESUME_SIZE,
        "default_resume_title": Config.DEFAULT_RESUME_TITLE,
        "default_resume_content": Config.DEFAULT_RESUME_CONTENT,
        "google_auth_key": f"{Config.GOOGLE_CLIENT_ID} {Config.GOOGLE_CLIENT_SECRET}" if Config.is_google_configured() else None
    }

    updated_fields = []
    for field in fields:
        if field in field_mapping:
            setattr(settings, field, field_mapping[field])
            updated_fields.append(field)

    if not updated_fields:
        logger.warning(f"Admin {admin_id} attempted to reset settings with no valid fields: {fields}")
        raise HTTPException(status_code=400, detail="No valid fields provided for reset")

    log = Log(
        user_id=admin_id,
        action="reset_settings",
        source="admin_action",
        details=f"Admin reset settings fields: {', '.join(updated_fields)}"
    )
    db.add(log)
    db.commit()
    db.refresh(settings)
    logger.info(f"Admin {admin_id} reset settings fields: {', '.join(updated_fields)}")
    return settings


def update_settings(db: Session, settings_update: SettingsUpdate) -> Settings:
    """Update application settings."""
    settings = db.query(Settings).first()
    if not settings:
        settings = initialize_settings(db)

    for key, value in settings_update.dict(exclude_unset=True).items():
        setattr(settings, key, value)
    db.commit()
    db.refresh(settings)
    logger.info("Settings updated successfully")
    return settings