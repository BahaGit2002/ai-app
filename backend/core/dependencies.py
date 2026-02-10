import re
import logging
from typing import Optional

from fastapi import HTTPException, Request, Depends
from sqlalchemy.orm import Session
from models.user import Role, RoleEndpoint, User
from models.endpoint import Endpoint
from db.database import get_db
from core.auth import get_current_user
from services.endpoint_utils import get_role_hierarchy
from services.guest_limit_service import guest_limit_service
from services.redis_cache_service import cache_service
from utils.get_ip import get_client_ip

logger = logging.getLogger(__name__)


def check_access_dependency(
    request: Request,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user),
) -> Optional[User]:
    if not check_access(request, db):
        raise HTTPException(status_code=403, detail="Access denied")
    return current_user


def check_access(request: Request, db: Session) -> bool:
    endpoint_path = request.url.path
    method = request.method

    user = getattr(request.state, "user", None)
    user_role = user.role.name if user and user.role else None

    is_public = _is_public_endpoint(endpoint_path, method, db)

    if is_public:
        if user:
            logger.info(
                f"Public endpoint accessed by authenticated user {user.id} "
                f"(role: {user_role}): {method} {endpoint_path}"
            )
        else:
            client_ip = get_client_ip(request)

            allowed = guest_limit_service.check_and_increment(
                ip=client_ip,
                endpoint_path=endpoint_path,
                method=method
            )

            if not allowed:
                raise HTTPException(
                    status_code=429,
                    detail="Guest request limit exceeded"
                )
        return True

    if not user:
        logger.warning(
            f"Access denied: authentication required for {method} {endpoint_path}"
        )
        raise HTTPException(
            status_code=401,
            detail="Authentication required"
        )

    if not user_role:
        logger.warning(f"User {user.id} has no role assigned")
        raise HTTPException(
            status_code=403,
            detail="Access denied: no role assigned"
        )

    has_permission = _check_permission_from_cache(
        user_role, endpoint_path, method, db
    )

    if not has_permission:
        logger.warning(
            f"Access denied for user {user.id} (role: {user_role}) "
            f"to {method} {endpoint_path}"
        )
        raise HTTPException(
            status_code=403,
            detail=f"Access denied: role '{user_role}' has no permission"
        )

    logger.info(
        f"Access granted for user {user.id} (role: {user_role}) "
        f"to {method} {endpoint_path}"
    )
    return True


def _is_public_endpoint(endpoint_path: str, method: str, db: Session) -> bool:
    if not cache_service.is_available:
        return _is_public_endpoint_from_db(endpoint_path, method, db)

    try:
        endpoints_data = cache_service.get_endpoints()

        if endpoints_data is None:
            logger.info("Cache miss: loading endpoints from DB to Redis")
            cache_service.load_endpoints(db)
            endpoints_data = cache_service.get_endpoints()

        if endpoints_data:
            for endpoint in endpoints_data:
                if path_matches(endpoint['endpoint_path'], endpoint_path) and endpoint['method'] == method:
                    roles_str = endpoint.get('roles', '')

                    if not roles_str or roles_str.strip().lower() in ['null', 'none', '']:
                        return True
                    return False

            logger.warning(f"Endpoint not found in cache: {method} {endpoint_path}")
            return _is_public_endpoint_from_db(endpoint_path, method, db)

        return _is_public_endpoint_from_db(endpoint_path, method, db)

    except Exception as e:
        logger.error(f"Error checking if endpoint is public from cache: {e}")
        return _is_public_endpoint_from_db(endpoint_path, method, db)


def _is_public_endpoint_from_db(endpoint_path: str, method: str, db: Session) -> bool:
    try:
        endpoints = db.query(Endpoint).filter(Endpoint.method == method).all()

        endpoint = next(
            (e for e in endpoints if path_matches(e.endpoint_path, endpoint_path)),
            None
        )

        if not endpoint:
            logger.warning(f"Endpoint not found in DB: {method} {endpoint_path}")
            return False

        role_endpoints_count = db.query(RoleEndpoint).filter(
            RoleEndpoint.endpoint_id == endpoint.id,
            RoleEndpoint.allowed == True
        ).count()

        is_public = role_endpoints_count == 0

        if is_public:
            logger.info(f"Endpoint is public (no roles assigned): {method} {endpoint_path}")

        return is_public

    except Exception as e:
        logger.error(f"Error checking if endpoint is public from DB: {e}")
        return False


def path_matches(template_path: str, actual_path: str) -> bool:
    pattern = re.sub(r'{[^/]+}', r'[^/]+', template_path)
    pattern = f"^{pattern}$"
    return re.match(pattern, actual_path) is not None


def _check_permission_from_cache(
    role_name: Optional[str],
    endpoint_path: str,
    method: str,
    db: Session
) -> bool:
    if not role_name:
        return False

    if not cache_service.is_available:
        logger.warning("Redis unavailable, checking permission from DB")
        return _check_permission_from_db(role_name, endpoint_path, method, db)

    try:
        endpoints_data = cache_service.get_endpoints()

        if endpoints_data is None:
            logger.info("Cache miss: loading endpoints from DB to Redis")
            cache_service.load_endpoints(db)
            endpoints_data = cache_service.get_endpoints()

            if endpoints_data is None:
                logger.error("Failed to load endpoints to cache")
                return _check_permission_from_db(
                    role_name, endpoint_path, method, db
                )

        for endpoint in endpoints_data:
            if path_matches(endpoint['endpoint_path'], endpoint_path) and endpoint['method'] == method:
                roles_str = endpoint.get('roles', '')
                if not roles_str:
                    return False

                allowed_roles = [r.strip() for r in roles_str.split(',')]
                if role_name in allowed_roles:
                    logger.info(
                        f"Access granted from cache: {role_name} -> {method} {endpoint_path}"
                    )
                    return True
                return False

        logger.warning(f"Endpoint not found in cache: {method} {endpoint_path}")
        return False

    except Exception as e:
        logger.error(f"Error checking permission from cache: {e}")
        return _check_permission_from_db(role_name, endpoint_path, method, db)


def _check_permission_from_db(
    role_name: Optional[str],
    endpoint_path: str,
    method: str,
    db: Session
) -> bool:
    if not role_name:
        return False

    try:
        endpoints = db.query(Endpoint).filter(Endpoint.method == method).all()

        endpoint = next(
            (e for e in endpoints if path_matches(e.endpoint_path, endpoint_path)),
            None
        )

        if not endpoint:
            logger.warning(f"Endpoint not found in DB: {method} {endpoint_path}")
            return False

        user_roles = get_role_hierarchy(db, role_name)

        for user_role_name in user_roles:
            role = db.query(Role).filter(Role.name == user_role_name).first()
            if not role:
                continue

            permission = db.query(RoleEndpoint).filter(
                RoleEndpoint.role_id == role.id,
                RoleEndpoint.endpoint_id == endpoint.id,
                RoleEndpoint.allowed == True
            ).first()

            if permission:
                logger.info(
                    f"Access granted from DB: {role_name} -> {method} {endpoint_path}"
                )
                return True

        return False

    except Exception as e:
        logger.error(f"Error checking permission from DB: {e}")
        return False
