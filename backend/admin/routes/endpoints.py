import logging
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from db.database import get_db
from core.auth import get_current_user
from models.user import User, Role, RoleEndpoint
from models.endpoint import Endpoint
from schemas import EndpointListResponse, PermissionUpdateRequest
from services.endpoint_utils import build_endpoints_data
from services.redis_cache_service import cache_service
from celery_app import sync_redis_with_db_task

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/endpoints")


@router.get(
    "",
    summary="Get all endpoints",
    response_model=EndpointListResponse
)
def get_all_endpoints(
    current_admin: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Retrieve all endpoints with their permissions. Requires admin access."""
    try:
        endpoints_data = cache_service.get_endpoints()
        if endpoints_data:
            logger.info("Endpoints retrieved from Redis cache")
            return {
                "total": len(endpoints_data),
                "endpoints": endpoints_data
            }

        logger.info("Cache miss or Redis unavailable, querying database")
        endpoints_data = build_endpoints_data(db)

        sync_redis_with_db_task.delay()

        return {"total": len(endpoints_data), "endpoints": endpoints_data}

    except Exception as e:
        logger.error(f"Error getting endpoint list: {e}")
        raise HTTPException(status_code=500, detail="Error getting endpoints")


@router.put("/permission/update")
def update_endpoint_roles(
    data: PermissionUpdateRequest,
    current_admin: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update role permissions for a specific endpoint. Requires admin access."""
    endpoint = (
        db.query(Endpoint)
        .filter(
            Endpoint.endpoint_path == data.path, Endpoint.method == data.method
        )
        .first()
    )

    if not endpoint:
        raise HTTPException(
            status_code=404,
            detail=f"Endpoint with path '{data.path}' and method '{data.method}' not found"
        )

    role = db.query(Role).filter(Role.name == data.roles).first()
    if not role:
        raise HTTPException(
            status_code=404, detail=f"Role '{data.roles}' not found"
        )

    role_endpoint = (
        db.query(RoleEndpoint)
        .filter(
            RoleEndpoint.role_id == role.id,
            RoleEndpoint.endpoint_id == endpoint.id
        )
        .first()
    )

    if role_endpoint:
        role_endpoint.allowed = data.allowed
    else:
        role_endpoint = RoleEndpoint(
            role_id=role.id,
            endpoint_id=endpoint.id,
            allowed=data.allowed
        )
        db.add(role_endpoint)

    try:
        db.commit()
        sync_redis_with_db_task.delay()
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=500, detail=f"Failed to update permission: {e}"
        )

    return {
        "message": "Permission successfully updated",
        "data": {
            "path": data.path,
            "method": data.method,
            "role": data.roles,
            "allowed": data.allowed
        }
    }
