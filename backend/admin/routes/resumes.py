import logging
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from db.database import get_db
from core.auth import get_current_user
from models.user import User
from schemas import ResumeUpdate, ResumeCreateAdmin, ResumeResponse
from crud.resumes import (
    get_resume, update_resume, get_all_resumes,
    delete_resume,
)
from services.resume_service import create_resume_with_bio

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/resumes")


@router.get("")
def get_resumes(
    current_admin: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Retrieve all resumes. Requires admin access."""
    return {"resumes": get_all_resumes(db)}


@router.get("/{resume_id}")
def get_resume_detail(
    resume_id: int,
    current_admin: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Retrieve resume by ID. Requires admin access."""
    resume = get_resume(db, resume_id)
    if not resume:
        raise HTTPException(status_code=404, detail="Resume not found")
    return resume


@router.post(
    "",
    summary="Create a new resume",
    status_code=status.HTTP_201_CREATED,
    response_model=ResumeResponse
)
def create_resume_endpoint(
    resume_data: ResumeCreateAdmin,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Create a new resume for the authenticated user.

    - **resume_data**: Resume data including title, layout_id, and data.
    - **current_user**: Authenticated user object.
    - **db**: Database session dependency.
    - Returns: Created ResumeResponse object.
    - Raises:
        - 400 if validation fails,
        - 500 if creation fails.
    """
    return create_resume_with_bio(
        db=db,
        resume_data=resume_data,
        target_user_id=resume_data.user_id,
        actor_user_id=current_user.id
    )


@router.put("/{resume_id}", summary="Update an existing resume")
def update_resume_endpoint(
    resume_id: int,
    request: ResumeUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Update an existing resume (admin access).

    - **resume_id**: The ID of the resume to update.
    - **request**: ResumeUpdate object with optional title, layout_id, and data.
    - **current_user**: Authenticated admin user object.
    - **db**: Database session dependency.

    Returns:
    - Success message.

    Raises:
    - **404** if the resume is not found.
    - **400** if the provided layout_id does not exist.
    - **500** if the update operation fails.
    """
    resume = get_resume(db, resume_id)
    return update_resume(db, resume, request)


@router.delete("/{resume_id}/delete")
def delete_resume_route(
    resume_id: int,
    current_admin: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Delete resume by ID. Requires admin access."""
    return {"message": delete_resume(db, resume_id)}
