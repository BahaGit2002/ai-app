from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List

from core.enums import Roles
from models.user import User
from core.dependencies import check_access_dependency
from schemas import UserProfileResponse, UpdateProfileRequest, ProfessionalBioUpdate, ResetProfileRequest, \
    UserSessionResponse
from services.user import update_profile, update_professional_bio, reset_professional_bio, reset_data, delete_account, \
    get_active_sessions, terminate_session, terminate_all_sessions
from core.auth import get_current_user
from db.database import get_db
import logging

router = APIRouter(prefix="/api/settings", tags=["settings"], dependencies=[Depends(check_access_dependency)])
router.ALLOWED_ROLE = Roles.USER
logger = logging.getLogger(__name__)


@router.put("/profileInformation", response_model=UserProfileResponse, summary="Update user profile")
async def update_profile_information(
        request: UpdateProfileRequest,
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db)
):
    """
    Update profile information for the authenticated user.

    - **request**: User profile data to update.
    - **current_user**: Authenticated user object.
    - **db**: Database session dependency.
    - Returns: Updated UserProfileResponse object.
    - Raises: 404 if user not found, 400 if email is taken, 500 if update fails.
    """
    try:
        return update_profile(db, current_user.id, request)
    except HTTPException as e:
        raise
    except Exception as e:
        logger.error(f"Failed to update profile for user {current_user.id}: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to update profile")


@router.put("/professionalBio", response_model=UserProfileResponse, summary="Update professional biography")
async def update_professional_bio_route(
        request: ProfessionalBioUpdate,
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db)
):
    """
    Update professional biography for the authenticated user.

    - **request**: Professional biography data to update.
    - **current_user**: Authenticated user object.
    - **db**: Database session dependency.
    - Returns: Updated UserProfileResponse object.
    - Raises: 404 if user not found, 500 if update fails.
    """
    try:
        return update_professional_bio(db, current_user.id, request)
    except HTTPException as e:
        raise
    except Exception as e:
        logger.error(f"Failed to update professional bio for user {current_user.id}: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to update professional bio")


@router.post("/professionalBio", response_model=UserProfileResponse, summary="Reset professional biography")
async def reset_professional_bio_route(
        request: ResetProfileRequest,
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db)
):
    """
    Reset professional biography fields for the authenticated user.

    - **request**: Password confirmation for reset.
    - **current_user**: Authenticated user object.
    - **db**: Database session dependency.
    - Returns: Updated UserProfileResponse object.
    - Raises: 404 if user not found, 401 if password is incorrect, 500 if reset fails.
    """
    try:
        return reset_professional_bio(db, current_user.id, request.currentPassword)
    except HTTPException as e:
        raise
    except Exception as e:
        logger.error(f"Failed to reset professional bio for user {current_user.id}: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to reset professional bio")


@router.post("/resetData", response_model=UserProfileResponse, summary="Reset all user data")
async def reset_user_data(
        request: ResetProfileRequest,
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db)
):
    """
    Reset all user profile data and delete resumes for the authenticated user.

    - **request**: Password confirmation for reset.
    - **current_user**: Authenticated user object.
    - **db**: Database session dependency.
    - Returns: Updated UserProfileResponse object.
    - Raises: 404 if user not found, 401 if password is incorrect, 500 if reset fails.
    """
    try:
        return reset_data(db, current_user.id, request.currentPassword)
    except HTTPException as e:
        raise
    except Exception as e:
        logger.error(f"Failed to reset data for user {current_user.id}: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to reset data")


@router.delete("/deleteAccount", summary="Deactivate user account")
async def delete_user_account(
        request: ResetProfileRequest,
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db)
):
    """
    Deactivate user account and reset all data for the authenticated user.

    - **request**: Password confirmation for account deletion.
    - **current_user**: Authenticated user object.
    - **db**: Database session dependency.
    - Returns: Success message.
    - Raises: 404 if user not found, 401 if password is incorrect, 500 if deletion fails.
    """
    try:
        return delete_account(db, current_user.id, request.currentPassword)
    except HTTPException as e:
        raise
    except Exception as e:
        logger.error(f"Failed to delete account for user {current_user.id}: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to delete account")


@router.get("/activeSessions", response_model=List[UserSessionResponse], summary="Get active user sessions")
async def get_active_sessions_route(
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db)
):
    """
    Retrieve active sessions for the authenticated user.

    - **current_user**: Authenticated user object.
    - **db**: Database session dependency.
    - Returns: List of UserSessionResponse objects.
    - Raises: 404 if user not found, 500 if query fails.
    """
    try:
        return get_active_sessions(db, current_user.id)
    except HTTPException as e:
        raise
    except Exception as e:
        logger.error(f"Failed to retrieve sessions for user {current_user.id}: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to retrieve sessions")


@router.delete("/activeSession", summary="Terminate a specific user session")
async def terminate_session_route(
        sessionId: str = Query(..., alias="sessionId"),
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db)
):
    """
    Terminate a specific session for the authenticated user.

    - **sessionId**: The ID of the session to terminate.
    - **current_user**: Authenticated user object.
    - **db**: Database session dependency.
    - Returns: Success message.
    - Raises: 404 if session not found, 500 if termination fails.
    """
    try:
        return terminate_session(db, current_user.id, sessionId)
    except HTTPException as e:
        raise
    except Exception as e:
        logger.error(f"Failed to terminate session for user {current_user.id}: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to terminate session")


@router.delete("/activeSessions", summary="Terminate all user sessions")
async def terminate_all_sessions_route(
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db)
):
    """
    Terminate all sessions for the authenticated user.

    - **current_user**: Authenticated user object.
    - **db**: Database session dependency.
    - Returns: Success message.
    - Raises: 404 if user not found, 500 if termination fails.
    """
    try:
        return terminate_all_sessions(db, current_user.id)
    except HTTPException as e:
        raise
    except Exception as e:
        logger.error(f"Failed to terminate all sessions for user {current_user.id}: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to terminate all sessions")
