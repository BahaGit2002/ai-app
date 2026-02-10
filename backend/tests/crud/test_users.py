import pytest
from datetime import datetime

from models.user import User, Role
from crud.users import get_all_users, get_user, delete_user


@pytest.mark.usefixtures("client")
def test_get_all_users(db_session):
    role = Role(name="TestRole")
    db_session.add(role)
    db_session.commit()

    unique_email = f"test_unique_{datetime.now().timestamp()}@example.com"
    user = User(email=unique_email, first_name="Test11", last_name="User1", password="password", role_id=role.id)
    db_session.add(user)
    db_session.commit()

    users = get_all_users(db_session)
    assert len(users) >= 1
    assert any(u.email == unique_email for u in users)


def test_get_user(db_session):
    role = Role(name="TestRole")
    db_session.add(role)
    db_session.commit()

    unique_email = f"test_unique_{datetime.now().timestamp()}@example.com"
    user = User(email=unique_email, first_name="Test", last_name="User", password="password", role_id=role.id)
    db_session.add(user)
    db_session.commit()

    fetched_user = get_user(db_session, user.id)
    assert fetched_user.email == unique_email


def test_delete_user(db_session):
    role = Role(name="TestRole")
    db_session.add(role)
    db_session.commit()

    unique_email = f"test_unique_{datetime.now().timestamp()}@example.com"
    user = User(
        email=unique_email,
        first_name="Test",
        last_name="User",
        password="password",
        role_id=role.id
    )
    db_session.add(user)
    db_session.commit()

    result = delete_user(db_session, user.id)
    assert result == "User deleted"

    deleted_user = get_user(db_session, user.id)
    assert deleted_user is None


def test_delete_user_not_found(db_session):
    from fastapi import HTTPException
    with pytest.raises(HTTPException) as exc_info:
        delete_user(db_session, 999999)

    assert exc_info.value.status_code == 404
    assert "User not found" in exc_info.value.detail
