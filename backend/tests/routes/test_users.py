import pytest
from sqlalchemy.orm import Session

from db.database import pwd_context
from models.user import User, Role, RoleEndpoint, UserBalance, Log
from models.endpoint import Endpoint
from services.redis_cache_service import cache_service


@pytest.fixture(autouse=True)
def setup_test_environment(db_session: Session):
    admin_role = db_session.query(Role).filter(Role.name == "admin").first()
    if not admin_role:
        admin_role = Role(name="admin")
        db_session.add(admin_role)

    user_role = db_session.query(Role).filter(Role.name == "user").first()
    if not user_role:
        user_role = Role(name="user")
        db_session.add(user_role)

    db_session.commit()

    if not db_session.query(User).filter(
            User.email == "admin@test.com"
    ).first():
        admin = User(
            email="admin@test.com",
            password=pwd_context.hash("admin123"),
            role_id=admin_role.id,
            first_name="Admin",
            last_name="User"
        )
        db_session.add(admin)
        db_session.flush()

        balance = UserBalance(
            user_id=admin.id, tokens=100, has_unlimited=False
        )
        db_session.add(balance)

    if not db_session.query(User).filter(
            User.email == "user@test.com"
    ).first():
        regular = User(
            email="user@test.com",
            password=pwd_context.hash("User|1234"),
            role_id=user_role.id,
            first_name="Regular",
            last_name="User"
        )
        db_session.add(regular)
        db_session.flush()

        balance = UserBalance(
            user_id=regular.id, tokens=100, has_unlimited=False
        )
        db_session.add(balance)

    db_session.commit()

    user_endpoints = [
        ("/api/users/me", "GET"),
        ("/api/users/change-password", "POST"),
        ("/api/users/update-profile", "PUT"),
        ("/api/users/balance", "GET"),
        ("/api/users/spend-tokens", "POST"),
        ("/api/users/add-transaction", "POST"),
    ]

    for path, method in user_endpoints:
        endpoint = db_session.query(Endpoint).filter_by(
            endpoint_path=path, method=method
        ).first()
        if not endpoint:
            endpoint = Endpoint(endpoint_path=path, method=method)
            db_session.add(endpoint)
            db_session.commit()
            db_session.refresh(endpoint)

        for role in [admin_role, user_role]:
            if not db_session.query(RoleEndpoint).filter_by(
                    role_id=role.id, endpoint_id=endpoint.id
            ).first():
                db_session.add(
                    RoleEndpoint(
                        role_id=role.id, endpoint_id=endpoint.id, allowed=True
                    )
                )

    db_session.commit()

    if cache_service.is_available:
        cache_service.load_endpoints(db_session)

    yield

    if cache_service.is_available:
        cache_service.redis.flushdb()


@pytest.fixture
def admin_user(db_session: Session) -> User:
    user = db_session.query(User).filter(
        User.email == "admin@test.com"
    ).first()
    assert user is not None, "Admin user должен существовать"
    return user


@pytest.fixture
def regular_user(db_session: Session) -> User:
    user = db_session.query(User).filter(User.email == "user@test.com").first()
    assert user is not None, "Обычный пользователь должен существовать"
    return user


@pytest.fixture
def auth_admin(client, admin_user: User):
    resp = client.post(
        "/api/auth/login",
        json={"email": "admin@test.com", "password": "admin123"}
    )
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


@pytest.fixture
def auth_user(client, regular_user: User):
    resp = client.post(
        "/api/auth/login",
        json={"email": "user@test.com", "password": "User|1234"}
    )
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


@pytest.fixture
def user_balance(db_session: Session, regular_user: User) -> UserBalance:
    balance = db_session.query(UserBalance).filter_by(
        user_id=regular_user.id
    ).first()
    assert balance is not None, "Обычный баланс должен существовать"
    return balance


@pytest.mark.parametrize("method,path", [
    ("GET", "/api/users/me"),
    ("GET", "/api/users/balance"),
])
def test_user_has_access_no_403(client, auth_user, method: str, path: str):
    response = client.request(method, path, headers=auth_user)
    assert response.status_code != 403, f"Пользователь получил 403 на {method} {path}"


@pytest.mark.parametrize("method,path", [
    ("GET", "/api/users/me"),
    ("GET", "/api/users/balance"),
])
def test_admin_has_access_no_403(client, auth_admin, method: str, path: str):
    response = client.request(method, path, headers=auth_admin)
    assert response.status_code != 403, f"Админ получил 403 на {method} {path}"


def test_unauthenticated_denied(client):
    response = client.get("/api/users/me")
    assert response.status_code == 401


def test_get_profile(client, auth_user):
    response = client.get("/api/users/me", headers=auth_user)
    assert response.status_code == 200
    data = response.json()
    assert data["email"] == "user@test.com"
    assert data["first_name"] == "Regular"


def test_admin_get_own_profile(client, auth_admin):
    response = client.get("/api/users/me", headers=auth_admin)
    assert response.status_code == 200
    assert response.json()["email"] == "admin@test.com"


def test_change_password_success(client, auth_user, db_session: Session):
    payload = {
        "currentPassword": "User|1234",
        "newPassword": "Newpassword*123",
        "confirmNewPassword": "Newpassword*123"
    }
    response = client.post("/api/users/change-password", headers=auth_user, json=payload)
    assert response.status_code == 200
    assert response.json()["message"] == "Пароль успешно обновлён"


def test_change_password_wrong_current(client, auth_user):
    payload = {
        "currentPassword": "wrong",
        "newPassword": "Newpassword*123",
        "confirmNewPassword": "Newpassword*123"
    }
    r = client.post("/api/users/change-password", headers=auth_user, json=payload)
    assert r.status_code == 401
    assert "Текущий пароль неверен" in r.json()["detail"]


def test_change_password_mismatch(client, auth_user):
    payload = {
        "currentPassword": "User|1234",
        "newPassword": "Newpassword*123",
        "confirmNewPassword": "Newpassword|123"
    }
    r = client.post("/api/users/change-password", headers=auth_user, json=payload)
    assert r.status_code == 400
    assert "Новые пароли не совпадают" in r.json()["detail"]


def test_change_password_same_as_current(client, auth_user):
    payload = {
        "currentPassword": "User|1234",
        "newPassword": "User|1234",
        "confirmNewPassword": "User|1234"
    }
    r = client.post("/api/users/change-password", headers=auth_user, json=payload)
    assert r.status_code == 400
    assert "должен отличаться от текущего" in r.json()["detail"]


def test_update_profile_success(client, auth_user, db_session: Session):
    payload = {
        "email": "newemail@test.com",
        "first_name": "NewName",
        "last_name": "NewLast",
        "phone": "+996555123456"
    }
    r = client.put("/api/users/update-profile", headers=auth_user, json=payload)
    assert r.status_code == 200
    assert r.json()["message"] == "Профиль успешно обновлён"

    user = db_session.query(User).filter(User.email == "newemail@test.com").first()
    assert user is not None
    assert user.first_name == "NewName"
    assert user.last_name == "NewLast"


def test_update_profile_duplicate_email(client, auth_user, admin_user: User):
    payload = {
        "email": "admin@test.com",
        "first_name": "NewName",
    }
    r = client.put("/api/users/update-profile", headers=auth_user, json=payload)
    assert r.status_code == 400
    assert "уже занят" in r.json()["detail"]


def test_get_balance_existing(client, auth_user, db_session: Session):
    r = client.get("/api/users/balance", headers=auth_user)
    assert r.status_code == 200
    data = r.json()
    assert data["tokens"] == 100
    assert data["has_unlimited"] is False

    balance = db_session.query(UserBalance).join(User).filter(
        User.email == "user@test.com"
    ).first()
    assert balance is not None
    assert balance.tokens == 100


def test_get_balance_creates_if_not_exists(client, auth_user, db_session: Session):
    user = db_session.query(User).filter_by(email="user@test.com").first()
    db_session.query(UserBalance).filter_by(user_id=user.id).delete()
    db_session.commit()

    r = client.get("/api/users/balance", headers=auth_user)
    assert r.status_code == 200
    assert r.json()["tokens"] >= 0


def test_spend_tokens_success(client, auth_user, db_session: Session):
    r = client.post("/api/users/spend-tokens", headers=auth_user, json={"amount": 30})
    assert r.status_code == 200
    assert r.json()["remaining"] == 70


def test_spend_tokens_insufficient(client, auth_user, db_session: Session):
    user = db_session.query(User).filter_by(email="user@test.com").first()
    db_session.query(UserBalance).filter_by(user_id=user.id).delete()
    db_session.add(UserBalance(user_id=user.id, tokens=10, has_unlimited=False))
    db_session.commit()

    r = client.post("/api/users/spend-tokens", headers=auth_user, json={"amount": 50})
    assert r.status_code == 400
    assert "Insufficient tokens" in r.json()["detail"]


def test_spend_tokens_unlimited(client, auth_user, db_session: Session):
    user = db_session.query(User).filter_by(email="user@test.com").first()
    db_session.query(UserBalance).filter_by(user_id=user.id).delete()
    db_session.add(UserBalance(user_id=user.id, tokens=999, has_unlimited=True))
    db_session.commit()

    r = client.post("/api/users/spend-tokens", headers=auth_user, json={"amount": 1000})
    assert r.status_code == 200

    balance = db_session.query(UserBalance).filter_by(user_id=user.id).first()
    assert balance.tokens == 999


def test_add_transaction_credit(client, auth_user, db_session: Session):
    r = client.post(
        "/api/users/add-transaction", headers=auth_user,
        json={"amount": 50, "transaction_type": "credit"}
    )
    assert r.status_code == 200
    assert r.json()["remaining"] > 0
    assert r.json()["transaction_type"] == "credit"


def test_add_transaction_debit_insufficient(
    client, auth_user, db_session: Session
):
    user = db_session.query(User).filter_by(email="user@test.com").first()
    db_session.query(UserBalance).filter_by(user_id=user.id).delete()
    db_session.add(
        UserBalance(user_id=user.id, tokens=20, has_unlimited=False)
    )
    db_session.commit()

    r = client.post(
        "/api/users/add-transaction", headers=auth_user,
        json={"amount": 50, "transaction_type": "debit"}
    )
    assert r.status_code == 400
    assert "Insufficient tokens" in r.json()["detail"]


def test_transaction_creates_log(client, auth_user, db_session: Session):
    r = client.post(
        "/api/users/add-transaction",
        headers=auth_user,
        json={"amount": 25, "transaction_type": "credit"}
    )
    assert r.status_code == 200, r.text

    log = (db_session.query(Log).join(User).filter(
        User.email == "user@test.com",
        Log.action == "credit",
        Log.amount == 25,
        Log.source == "user_action"
    ).first())

    assert log is not None, "Лог транзакции не был создан"
    assert log.amount == 25
    assert log.action == "credit"
    assert log.source == "user_action"
