from sqlalchemy.orm import Session
from sqlalchemy import func, asc
from models.endpoint import Endpoint
from models.user import Role, RoleEndpoint


def get_role_hierarchy(db: Session, role_name: str) -> list[str]:
    roles = [role_name]
    role = db.query(Role).filter(Role.name == role_name).first()
    if not role:
        return roles

    current = role
    while current.parent_id:
        parent = db.query(Role).filter(Role.id == current.parent_id).first()
        if parent:
            roles.append(parent.name)
            current = parent
        else:
            break
    return roles


def build_endpoints_data(db: Session) -> list[dict]:
    query = (
        db.query(
            Endpoint.id,
            Endpoint.endpoint_path,
            Endpoint.method,
            Endpoint.description,
            Endpoint.updated_at,
            func.string_agg(Role.name, ',').label('direct_roles')
        )
        .outerjoin(
            RoleEndpoint,
            (Endpoint.id == RoleEndpoint.endpoint_id) & (RoleEndpoint.allowed == True)
        )
        .outerjoin(Role, RoleEndpoint.role_id == Role.id)
        .group_by(
            Endpoint.id,
            Endpoint.endpoint_path,
            Endpoint.method,
            Endpoint.description,
            Endpoint.updated_at
        )
        .order_by(asc(Endpoint.id))
        .all()
    )

    result = []
    for ep in query:
        all_roles = set()
        if ep.direct_roles:
            for role_name in ep.direct_roles.split(','):
                all_roles.update(get_role_hierarchy(db, role_name))

        result.append({
            "id": ep.id,
            "endpoint_path": ep.endpoint_path,
            "method": ep.method.value,
            "roles": ','.join(sorted(all_roles)) if all_roles else None,
            "description": ep.description,
            "updated_at": ep.updated_at.isoformat() if ep.updated_at else None,
        })

    return result
