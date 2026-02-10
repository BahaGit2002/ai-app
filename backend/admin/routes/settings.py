import logging
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from db.database import get_db
from core.auth import get_current_user
from models.user import User, Log
from schemas import SettingsUpdate, GoogleAuthUpdate, SettingsReset
from services.settings import (
    get_settings, update_settings,
    reset_settings_fields,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/settings")


@router.get("")
def get_settings_route(
    current_admin: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Retrieve application settings. Requires admin access."""
    settings = get_settings(db)
    return {"settings": settings}


@router.put("")
def update_settings_route(
    settings_update: SettingsUpdate,
    current_admin: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update application settings. Requires admin access."""
    settings = update_settings(db, settings_update)
    log = Log(
        user_id=current_admin.id,
        action="update_settings",
        source="admin_action",
        details=f"Admin updated settings: {settings_update.dict(exclude_unset=True)}"
    )
    db.add(log)
    db.commit()
    logger.info(
        f"Admin {current_admin.id} updated settings: {settings_update.dict(exclude_unset=True)}"
    )
    return settings


@router.put("/tokens")
def update_initial_tokens(
    data: dict,
    current_admin: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update initial token amount for new users. Requires admin access."""
    settings = get_settings(db)
    if not settings:
        raise HTTPException(status_code=404, detail="Settings not found")

    initial_tokens = data.get("initial_tokens")
    if initial_tokens is None or initial_tokens < 0:
        raise HTTPException(
            status_code=400,
            detail="initial_tokens is required and cannot be negative"
        )

    settings.initial_tokens = initial_tokens
    db.commit()
    db.refresh(settings)

    logger.info(
        f"Admin {current_admin.id} updated initial_tokens to {initial_tokens}"
    )
    return {
        "message": "Initial tokens updated", "initial_tokens": initial_tokens
    }


@router.put("/google-auth", summary="Update Google OAuth credentials")
def update_google_auth(
    google_auth: GoogleAuthUpdate,
    current_admin: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update Google OAuth credentials. Requires admin access."""
    settings = get_settings(db)
    google_auth_key = f"{google_auth.client_id} {google_auth.client_secret}"
    settings.google_auth_key = google_auth_key
    db.commit()
    db.refresh(settings)

    logger.info(f"Admin {current_admin.id} updated Google OAuth credentials")
    return {
        "message": "Google OAuth credentials updated successfully",
        "has_google_auth": bool(google_auth_key.strip())
    }


@router.post(
    "/reset", summary="Reset specific settings fields to Config values"
)
def reset_settings(
    reset_data: SettingsReset,
    current_admin: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Reset specified settings fields to values from Config."""
    try:
        settings = reset_settings_fields(
            db, reset_data.fields, current_admin.id
        )
        return {
            "message": f"Settings fields {', '.join(reset_data.fields)} reset successfully",
            "settings": settings
        }
    except ValueError as e:
        logger.warning(
            f"Admin {current_admin.id} failed to reset settings: {str(e)}"
        )
        raise HTTPException(status_code=400, detail=str(e))
