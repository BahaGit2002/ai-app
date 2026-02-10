import logging
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from db.database import get_db
from core.auth import get_current_user
from models.user import User, Role, Log
from crud.users import get_all_roles
from schemas import RoleCreate, RoleResponse, RoleUpdate
from services.role_service import on_role_change
from celery_app import sync_redis_with_db_task

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/roles")


@router.get("")
def get_roles(
    current_admin: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Retrieve all roles. Requires admin access."""
    return {"roles": get_all_roles(db)}


@router.post("", response_model=RoleResponse, summary="Create a new role")
def create_role(
    role_data: RoleCreate,
    current_admin: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Create a new role. Requires admin access."""
    if db.query(Role).filter(Role.name == role_data.name).first():
        raise HTTPException(status_code=400, detail="Role name already exists")

    if role_data.parent_id is not None:
        parent_role = db.query(Role).filter(
            Role.id == role_data.parent_id
        ).first()
        if not parent_role:
            raise HTTPException(
                status_code=400, detail="Parent role not found"
            )

    new_role = Role(
        name=role_data.name,
        description=role_data.description,
        parent_id=role_data.parent_id
    )
    db.add(new_role)
    db.commit()
    db.refresh(new_role)

    sync_redis_with_db_task.delay()

    logger.info(
        f"Admin {current_admin.id} created role: {new_role.name} (ID: {new_role.id})"
    )
    return new_role


@router.put("/{role_id}")
def update_role(
    role_id: int,
    data: RoleUpdate,
    current_admin: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update role. Requires admin access."""
    role = db.query(Role).get(role_id)
    if not role:
        raise HTTPException(status_code=404, detail="Role not found")

    if data.parent_id is not None:
        parent_role = db.query(Role).filter(Role.id == data.parent_id).first()
        if not parent_role:
            raise HTTPException(
                status_code=400, detail="Parent role not found"
            )

    if data.name is not None:
        role.name = data.name
    if data.description is not None:
        role.description = data.description
    if data.parent_id is not None:
        role.parent_id = data.parent_id

    db.commit()
    db.refresh(role)

    sync_redis_with_db_task.delay()

    logger.info(
        f"Admin {current_admin.id} updated role {role_id}: "
        f"name='{role.name}', description={role.description}, parent_id={role.parent_id}"
    )
    return {"message": "Role updated", "role": role}


@router.delete("/{role_id}")
def delete_role(
    role_id: int,
    current_admin: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Delete a role. Requires admin access."""
    role = db.query(Role).get(role_id)
    if not role:
        raise HTTPException(status_code=404, detail="Role not found")
    if role.users:
        raise HTTPException(
            status_code=400, detail="Cannot delete role with associated users"
        )

    db.delete(role)
    db.commit()

    sync_redis_with_db_task.delay()

    logger.info(f"Admin {current_admin.id} deleted role {role_id}")
    return {"message": "Role deleted", "role_id": role_id}


# User-Role Assignment Endpoints

@router.put("/users/{user_id}/role")
def assign_role_to_user(
    request: Request,
    user_id: int,
    data: dict,
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_user)
):
    """Assign a role to a user. Requires admin access."""
    role_id = data.get("role_id")
    if not role_id:
        raise HTTPException(status_code=400, detail="role_id is required")

    user = db.query(User).get(user_id)
    role = db.query(Role).get(role_id)

    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if not role:
        raise HTTPException(status_code=404, detail="Role not found")

    user.role_id = role_id
    on_role_change(db, user_id, role.name, request)

    log = Log(
        user_id=user_id,
        action="assign_role",
        source="admin_action",
        details=f"Admin assigned role {role_id} to user {user_id}"
    )
    db.add(log)
    db.commit()
    db.refresh(user)

    logger.info(
        f"Admin {current_admin.id} assigned role {role_id} to user {user_id}"
    )
    return {
        "message": "Role assigned to user", "user_id": user_id,
        "role_id": role_id
    }


@router.get("/users/{user_id}/role")
def get_user_role(
    user_id: int,
    current_admin: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Retrieve the role of a user. Requires admin access."""
    user = db.query(User).get(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return {
        "user_id": user_id,
        "role_id": user.role_id,
        "role_name": user.role.name if user.role else None
    }


@router.put("/users/batch")
def batch_assign_roles(
    request: Request,
    data: dict,
    current_admin: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Batch assign roles to multiple users. Requires admin access."""
    user_roles = data.get("user_roles", [])
    if not user_roles:
        raise HTTPException(status_code=400, detail="user_roles is required")

    for user_data in user_roles:
        user_id = user_data.get("user_id")
        role_id = user_data.get("role_id")

        if not user_id or not role_id:
            raise HTTPException(
                status_code=400,
                detail="user_id and role_id are required for each entry"
            )

        user = db.query(User).get(user_id)
        if not user:
            raise HTTPException(
                status_code=404, detail=f"User {user_id} not found"
            )

        role = db.query(Role).get(role_id)
        if not role:
            raise HTTPException(
                status_code=404, detail=f"Role {role_id} not found"
            )

        user.role_id = role_id
        on_role_change(db, user_id, role.name, request)
        logger.info(
            f"Admin {current_admin.id} assigned role {role_id} to user {user_id} in batch"
        )

    db.commit()
    return {"message": "Roles assigned to users", "updated": len(user_roles)}


@router.delete("/users/batch")
def batch_remove_roles(
    data: dict,
    current_admin: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Batch remove roles from multiple users. Requires admin access."""
    user_ids = data.get("user_ids", [])
    if not user_ids:
        raise HTTPException(status_code=400, detail="user_ids is required")

    default_role = db.query(Role).filter_by(name="user").first()
    if not default_role:
        raise HTTPException(
            status_code=500, detail="Default role 'user' not found"
        )

    for user_id in user_ids:
        user = db.query(User).get(user_id)
        if not user:
            raise HTTPException(
                status_code=404, detail=f"User {user_id} not found"
            )

        user.role_id = default_role.id
        logger.info(
            f"Admin {current_admin.id} removed role from user {user_id} in batch"
        )

    db.commit()
    return {"message": "Roles removed from users", "updated": len(user_ids)}


@router.delete("/users/{user_id}/role")
def remove_role_from_user(
    user_id: int,
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_user)
):
    """Remove role from a specific user. Requires admin access."""
    user = db.query(User).get(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    default_role = db.query(Role).filter_by(name="user").first()
    user.role_id = default_role.id if default_role else None

    log = Log(
        user_id=user_id,
        action="remove_role",
        source="admin_action",
        details=f"Admin removed role from user {user_id}"
    )
    db.add(log)
    db.commit()
    db.refresh(user)

    logger.info(f"Admin {current_admin.id} removed role from user {user_id}")
    return {
        "message": "Role removed from user", "user_id": user_id,
        "role_id": user.role_id
    }
