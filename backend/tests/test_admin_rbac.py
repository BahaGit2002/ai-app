import pytest
from sqlalchemy.orm import Session

from db.database import pwd_context
from models.user import User, Role, RoleEndpoint
from models.endpoint import Endpoint
from services.redis_cache_service import cache_service


@pytest.fixture(autouse=True)
def setup_test_environment(db_session: Session):
    admin_role = db_session.query(Role).filter(Role.name == "admin").first()
    if not admin_role:
        admin_role = Role(name="admin")
        db_session.add(admin_role)
        db_session.commit()
        db_session.refresh(admin_role)

    required_endpoints = [
        ("/api/admin/users", "GET"),
        ("/api/admin/settings", "GET"),
        ("/api/admin/settings", "PUT"),
        ("/api/admin/endpoints", "GET"),
        ("/api/admin/prompts/", "GET"),
        ("/api/admin/layouts", "POST"),
    ]

    for path, method in required_endpoints:
        endpoint = db_session.query(Endpoint).filter_by(
            endpoint_path=path,
            method=method
        ).first()

        if not endpoint:
            endpoint = Endpoint(endpoint_path=path, method=method)
            db_session.add(endpoint)
            db_session.commit()
            db_session.refresh(endpoint)

        if not db_session.query(RoleEndpoint).filter_by(
                role_id=admin_role.id,
                endpoint_id=endpoint.id
        ).first():
            db_session.add(RoleEndpoint(
                role_id=admin_role.id,
                endpoint_id=endpoint.id,
                allowed=True
            ))

    db_session.commit()

    if cache_service.is_available:
        cache_service.load_endpoints(db_session)

    yield

    if cache_service.is_available:
        cache_service.redis.flushdb()


@pytest.fixture
def admin_role(db_session: Session) -> Role:
    role = db_session.query(Role).filter(Role.name == "admin").first()
    assert role, "Роль admin должна быть создана в setup_test_environment"
    return role


@pytest.fixture
def user_role(db_session: Session) -> Role:
    role = db_session.query(Role).filter(Role.name == "user").first()
    if not role:
        role = Role(name="user")
        db_session.add(role)
        db_session.commit()
        db_session.refresh(role)
    return role


@pytest.fixture
def admin_user(db_session: Session, admin_role: Role) -> User:
    user = db_session.query(User).filter(User.email == "admin@test.com").first()
    if user:
        return user
    user = User(
        email="admin@test.com",
        password=pwd_context.hash("admin123"),
        role_id=admin_role.id
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture
def regular_user(db_session: Session, user_role: Role) -> User:
    user = db_session.query(User).filter(User.email == "user@test.com").first()
    if user:
        return user
    user = User(
        email="user@test.com",
        password=pwd_context.hash("user123"),
        role_id=user_role.id
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture
def auth_admin(client, admin_user: User):
    resp = client.post("/api/auth/login", json={"email": "admin@test.com", "password": "admin123"})
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


@pytest.fixture
def auth_user(client, regular_user: User):
    resp = client.post("/api/auth/login", json={"email": "user@test.com", "password": "user123"})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


@pytest.mark.parametrize("method,path", [
    ("GET",  "/api/admin/users"),
    ("GET",  "/api/admin/settings"),
    ("GET",  "/api/admin/endpoints"),
    ("GET",  "/api/admin/prompts/"),
    ("POST", "/api/admin/layouts"),
    ("PUT",  "/api/admin/settings"),
])
def test_admin_has_access_no_403(client, auth_admin, method: str, path: str):
    json = {} if method in ("POST", "PUT") else None
    response = client.request(method, path, headers=auth_admin, json=json)

    assert response.status_code != 403


@pytest.mark.parametrize("method,path", [
    ("GET", "/api/admin/users"),
    ("GET", "/api/admin/settings"),
    ("GET", "/api/admin/endpoints"),
    ("GET", "/api/admin/prompts/"),
])
def test_regular_user_denied_403(client, auth_user, method: str, path: str):
    response = client.request(method, path, headers=auth_user)
    assert response.status_code == 403
    assert "Access denied" in response.json().get("detail", "")


def test_custom_role_granted_specific_access(client, db_session: Session, regular_user):
    tester_role = Role(name="tester")
    db_session.add(tester_role)
    db_session.commit()

    endpoint = db_session.query(Endpoint).filter_by(
        endpoint_path="/api/admin/users", method="GET"
    ).first()
    assert endpoint

    db_session.add(RoleEndpoint(
        role_id=tester_role.id,
        endpoint_id=endpoint.id,
        allowed=True
    ))
    db_session.commit()
    cache_service.load_endpoints(db_session)

    regular_user.role_id = tester_role.id
    db_session.commit()

    resp = client.post("/api/auth/login", json={"email": "user@test.com", "password": "user123"})
    headers = {"Authorization": f"Bearer {resp.json()['access_token']}"}

    r1 = client.get("/api/admin/users", headers=headers)
    assert r1.status_code == 200

    r2 = client.get("/api/admin/settings", headers=headers)
    assert r2.status_code == 403
