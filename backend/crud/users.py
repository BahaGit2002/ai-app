from fastapi import HTTPException
from sqlalchemy.orm import Session, joinedload
from models.user import User, Role
from passlib.context import CryptContext
from schemas import UserUpdate

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def get_all_users(db: Session) -> list[User]:
    return db.query(User).options(joinedload(User.role)).all()

def get_user(db: Session, user_id: int) -> User:
    """Retrieve a user by ID. Should be called within an authorized context."""
    return db.query(User).filter(User.id == user_id).first()

def get_user_by_email(db: Session, email: str) -> User:
    """Retrieve a user by email. Should be called within an authorized context."""
    return db.query(User).filter(User.email == email).first()

def update_user(db: Session, user_id: int, user_update: UserUpdate) -> User:
    """Update user by ID with provided data. Should be called within an authorized context."""
    db_user = db.query(User).filter(User.id == user_id).first()
    if db_user:
        for key, value in user_update.dict(exclude_unset=True).items():
            setattr(db_user, key, value)
        db.commit()
        db.refresh(db_user)
    return db_user

def delete_user(db: Session, user_id: int) -> str:
    """Delete user by ID. Should be called within an authorized context."""
    db_user = db.query(User).filter(User.id == user_id).first()
    if db_user:
        db.delete(db_user)
        db.commit()
        return "User deleted"
    raise HTTPException(status_code=404, detail="User not found")

def get_all_roles(db: Session) -> list[Role]:
    """Retrieve all roles. Should be called within an authorized context."""
    return db.query(Role).all()
