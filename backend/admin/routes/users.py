import logging
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from db.database import get_db
from core.auth import get_current_user
from models.user import User
from crud.users import (
    get_all_users, get_user, get_user_by_email,
    update_user, delete_user,
)
from schemas import UserUpdate

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/users")


@router.get("")
def get_users(
    current_admin: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Retrieve all users. Requires admin access."""
    return {"users": get_all_users(db)}


@router.get("/{user_id}")
def get_user_detail(
    user_id: int,
    current_admin: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Retrieve a user by ID. Requires admin access."""
    user = get_user(db, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


@router.get("/email/{email}")
def get_user_by_email_detail(
    email: str,
    current_admin: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Retrieve a user by email. Requires admin access."""
    user = get_user_by_email(db, email)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


@router.put("/{user_id}")
def update_user_detail(
    user_id: int,
    user_update: UserUpdate,
    current_admin: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update user details. Requires admin access."""
    user = update_user(db, user_id, user_update)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


@router.delete("/{user_id}/delete")
def delete_user_route(
    user_id: int,
    current_admin: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Delete user by ID. Requires admin access."""
    return {"message": delete_user(db, user_id)}


@router.get("")
def get_all_users_with_roles(current_admin: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Retrieve all users with their roles. Requires admin access."""
    users = db.query(User).all()
    return {
        "users": [{"id": u.id, "email": u.email, "role_id": u.role_id, "role_name": u.role.name if u.role else None} for
                  u in users]
    }
