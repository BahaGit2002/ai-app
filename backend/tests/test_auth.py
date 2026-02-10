import pytest
from datetime import datetime, timedelta, timezone
from unittest.mock import Mock, patch
from fastapi import HTTPException
from jose import jwt

from auth.jwt import generate_token, generate_token_pair, hash_refresh_token
from services.session_service import (
    create_session,
    deactivate_session,
    validate_refresh_token,
    get_active_session,
)
from models.user import User, Role, UserBalance, UserSession
from core.config import Config


class TestAuthEndpoints:
    """Tests for authentication endpoints"""

    @pytest.fixture(autouse=True)
    def setup(self, db_session):
        """Setup test data before each test"""
        self.db = db_session

        # Create roles
        admin_role = Role(name="admin")
        user_role = Role(name="user")
        self.db.add_all([admin_role, user_role])
        self.db.commit()
        self.db.refresh(admin_role)
        self.db.refresh(user_role)

        self.admin_role = admin_role
        self.user_role = user_role

    def test_register_first_user_is_admin(self, client):
        """First registered user should get admin role"""
        payload = {
            "email": "admin@test.com",
            "password": "Password123!",
            "confirmPassword": "Password123!",
            "first_name": "Admin",
            "last_name": "User",
            "about": "Test admin",
            "phone": "+1234567890"
        }

        response = client.post("/api/auth/register", json=payload)

        assert response.status_code == 201
        data = response.json()
        assert "access_token" in data
        assert "refresh_token" in data
        assert data["message"] == "Регистрация успешна"

        # Verify user is admin
        user = self.db.query(User).filter_by(email="admin@test.com").first()
        assert user is not None
        assert user.role.name == "admin"

    def test_register_second_user_is_not_admin(self, client):
        """Second registered user should get user role"""
        # Register first user
        first_payload = {
            "email": "first@test.com",
            "password": "Password123!",
            "confirmPassword": "Password123!",
            "first_name": "First",
            "last_name": "User",
            "about": "First user",
            "phone": "+1111111111"
        }
        client.post("/api/auth/register", json=first_payload)

        # Register second user
        second_payload = {
            "email": "second@test.com",
            "password": "Password123!",
            "confirmPassword": "Password123!",
            "first_name": "Second",
            "last_name": "User",
            "about": "Second user",
            "phone": "+2222222222"
        }

        response = client.post("/api/auth/register", json=second_payload)

        assert response.status_code == 201

        # Verify user is not admin
        user = self.db.query(User).filter_by(email="second@test.com").first()
        assert user is not None
        assert user.role.name == "user"

    def test_register_missing_fields(self, client):
        """Registration should fail with missing required fields"""
        payload = {
            "email": "test@test.com",
            "password": "Password123!"
            # Missing other required fields
        }

        response = client.post("/api/auth/register", json=payload)

        # FastAPI returns 422 for validation errors
        assert response.status_code == 422

    def test_register_password_mismatch(self, client):
        """Registration should fail when passwords don't match"""
        payload = {
            "email": "test@test.com",
            "password": "Password123!",
            "confirmPassword": "DifferentPassword123!",
            "first_name": "Test",
            "last_name": "User",
            "about": "Test user",
            "phone": "+1234567890"
        }

        response = client.post("/api/auth/register", json=payload)

        assert response.status_code == 400
        assert "Пароли не совпадают" in response.json()["detail"]

    def test_register_duplicate_email(self, client):
        """Registration should fail with duplicate email"""
        payload = {
            "email": "duplicate@test.com",
            "password": "Password123!",
            "confirmPassword": "Password123!",
            "first_name": "Test",
            "last_name": "User",
            "about": "Test user",
            "phone": "+1234567890"
        }

        # Register first time
        response1 = client.post("/api/auth/register", json=payload)
        assert response1.status_code == 201

        # Try to register again
        response2 = client.post("/api/auth/register", json=payload)
        assert response2.status_code == 400
        assert "уже существует" in response2.json()["detail"]

    def test_login_success(self, client, db_session):
        """Successful login should return tokens"""
        # Create user first
        from db.database import pwd_context
        hashed_password = pwd_context.hash("Password123!")
        user = User(
            email="login@test.com",
            password=hashed_password,
            first_name="Login",
            last_name="User",
            about="Test",
            phone="+1234567890",
            role_id=self.user_role.id
        )
        user.balance = UserBalance(tokens=100, has_unlimited=False)
        db_session.add(user)
        db_session.commit()

        # Login
        payload = {
            "email": "login@test.com",
            "password": "Password123!"
        }

        response = client.post("/api/auth/login", json=payload)

        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert "refresh_token" in data
        assert data["message"] == "Вход выполнен успешно"

    def test_login_invalid_credentials(self, client, db_session):
        """Login should fail with invalid credentials"""
        # Create user
        from db.database import pwd_context
        hashed_password = pwd_context.hash("Password123!")
        user = User(
            email="test@test.com",
            password=hashed_password,
            first_name="Test",
            last_name="User",
            about="Test",
            phone="+1234567890",
            role_id=self.user_role.id
        )
        user.balance = UserBalance(tokens=100, has_unlimited=False)
        db_session.add(user)
        db_session.commit()

        # Try to login with wrong password
        payload = {
            "email": "test@test.com",
            "password": "WrongPassword123!"
        }

        response = client.post("/api/auth/login", json=payload)

        assert response.status_code == 401
        assert "Неверный email или пароль" in response.json()["detail"]

    def test_login_missing_fields(self, client):
        """Login should fail with missing credentials"""
        payload = {"email": "test@test.com"}

        response = client.post("/api/auth/login", json=payload)

        # FastAPI returns 422 for validation errors
        assert response.status_code == 422

    @patch('services.session_service.cache_service')
    def test_refresh_token_success(self, mock_cache, client, db_session):
        """Refresh token should return new access token"""
        from db.database import pwd_context
        user = User(
            email="refresh@test.com",
            password=pwd_context.hash("Password123!"),
            first_name="Refresh",
            last_name="User",
            about="Test",
            phone="+1234567890",
            role_id=self.user_role.id
        )
        user.balance = UserBalance(tokens=100, has_unlimited=False)
        db_session.add(user)
        db_session.commit()
        db_session.refresh(user)

        # Generate tokens
        access_token, refresh_token = generate_token_pair(
            user.id, user.role.name, "test-session-id"
        )

        # Create session in DB
        hashed_token = hash_refresh_token(refresh_token)
        session = UserSession(
            user_id=user.id,
            session_id="test-session-id",
            refresh_token=hashed_token,
            device_info="test-agent",
            is_active=True
        )
        db_session.add(session)
        db_session.commit()

        # Mock cache to return session data
        mock_cache.get_session.return_value = {
            "user_id": user.id,
            "refresh_token": hashed_token,
            "is_active": True,
            "device_info": "test-agent"
        }
        mock_cache.redis.hset.return_value = None

        # Refresh token
        payload = {"refresh_token": refresh_token}
        response = client.post("/api/auth/refresh", json=payload)

        print(f'{response.json()=}')

        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data

    def test_refresh_token_invalid(self, client):
        """Refresh should fail with invalid token"""
        payload = {"refresh_token": "invalid-token"}

        response = client.post("/api/auth/refresh", json=payload)

        assert response.status_code == 401

    @patch('services.redis_cache_service.cache_service')
    def test_logout_success(self, mock_cache, client, db_session):
        """Logout should deactivate session"""
        # Create user and session
        from db.database import pwd_context
        user = User(
            email="logout@test.com",
            password=pwd_context.hash("Password123!"),
            first_name="Logout",
            last_name="User",
            about="Test",
            phone="+1234567890",
            role_id=self.user_role.id
        )
        user.balance = UserBalance(tokens=100, has_unlimited=False)
        db_session.add(user)
        db_session.commit()
        db_session.refresh(user)

        # Create session
        mock_request = Mock()
        mock_request.headers.get.return_value = "test-user-agent"

        access_token, refresh_token = generate_token_pair(
            user.id, user.role.name, "logout-session-id"
        )

        create_session(
            db_session, "logout-session-id", user.id, refresh_token,
            mock_request
        )

        # Mock cache
        mock_cache.deactivate_session.return_value = None

        # Logout (mocking authentication)
        with patch('core.auth.get_current_user', return_value=user):
            mock_request_state = Mock()
            mock_request_state.state.session_id = "logout-session-id"

            with patch('fastapi.Request', return_value=mock_request_state):
                response = client.post(
                    "/api/auth/logout",
                    headers={"Authorization": f"Bearer {access_token}"}
                )

        # Verify session is deactivated
        session = db_session.query(UserSession).filter_by(
            session_id="logout-session-id"
        ).first()
        assert session is not None
        assert session.is_active is False


class TestJWTFunctions:
    """Tests for JWT token functions"""

    def test_generate_token_with_defaults(self):
        """Generate token with default expiration"""
        token = generate_token(user_id=1, token_type="access")

        assert token is not None
        assert isinstance(token, str)

        # Decode and verify
        payload = jwt.decode(token, Config.SECRET_KEY, algorithms=["HS256"])
        assert payload["sub"] == "1"
        assert payload["type"] == "access"
        assert "exp" in payload

    def test_generate_token_with_custom_expiration(self):
        """Generate token with custom expiration"""
        custom_expires = timedelta(minutes=15)
        token = generate_token(
            user_id=1,
            token_type="access",
            expires=custom_expires
        )

        payload = jwt.decode(token, Config.SECRET_KEY, algorithms=["HS256"])
        exp_time = datetime.fromtimestamp(payload["exp"], tz=timezone.utc)
        now = datetime.now(timezone.utc)

        # Check expiration is approximately 15 minutes from now
        time_diff = exp_time - now
        assert 14 * 60 < time_diff.total_seconds() < 16 * 60

    def test_generate_token_with_extra_claims(self):
        """Generate token with extra claims"""
        extra_claims = {"role": "admin", "session_id": "test-session"}
        token = generate_token(
            user_id=1,
            token_type="access",
            extra_claims=extra_claims
        )

        payload = jwt.decode(token, Config.SECRET_KEY, algorithms=["HS256"])
        assert payload["role"] == "admin"
        assert payload["session_id"] == "test-session"

    def test_generate_token_pair(self):
        """Generate access and refresh token pair"""
        access_token, refresh_token = generate_token_pair(
            user_id=1,
            role="user",
            session_id="test-session"
        )

        assert access_token is not None
        assert refresh_token is not None
        assert access_token != refresh_token

        # Verify both tokens
        access_payload = jwt.decode(
            access_token, Config.SECRET_KEY, algorithms=["HS256"]
        )
        refresh_payload = jwt.decode(
            refresh_token, Config.SECRET_KEY, algorithms=["HS256"]
        )

        assert access_payload["type"] == "access"
        assert refresh_payload["type"] == "refresh"
        assert access_payload["role"] == "user"
        assert refresh_payload["role"] == "user"

    def test_hash_refresh_token(self):
        """Hash refresh token consistently"""
        token = "test-refresh-token"

        hash1 = hash_refresh_token(token)
        hash2 = hash_refresh_token(token)

        assert hash1 == hash2
        assert len(hash1) == 64  # SHA256 produces 64 hex characters
        assert hash1 != token


class TestSessionService:
    """Tests for session service functions"""

    @pytest.fixture(autouse=True)
    def setup(self, db_session):
        """Setup test data"""
        self.db = db_session

        # Create role and user
        role = Role(name="user")
        self.db.add(role)
        self.db.commit()
        self.db.refresh(role)

        from db.database import pwd_context
        user = User(
            email="session@test.com",
            password=pwd_context.hash("Password123!"),
            first_name="Session",
            last_name="User",
            about="Test",
            phone="+1234567890",
            role_id=role.id
        )
        user.balance = UserBalance(tokens=100, has_unlimited=False)
        self.db.add(user)
        self.db.commit()
        self.db.refresh(user)

        self.user = user

    @patch('services.session_service.cache_service')
    def test_create_session(self, mock_cache, db_session):
        """Create session successfully"""
        mock_request = Mock()
        mock_request.headers.get.return_value = "Mozilla/5.0"

        # Configure mock
        mock_cache.set_session = Mock(return_value=None)

        _, refresh_token = generate_token_pair(
            self.user.id, "user", "create-session-id"
        )

        session = create_session(
            db_session,
            "create-session-id",
            self.user.id,
            refresh_token,
            mock_request
        )

        assert session is not None
        assert session.session_id == "create-session-id"
        assert session.user_id == self.user.id
        assert session.is_active is True
        assert session.device_info == "Mozilla/5.0"

        # Verify cache was called
        assert mock_cache.set_session.call_count == 1
        call_args = mock_cache.set_session.call_args
        assert call_args[0][0] == "create-session-id"
        assert call_args[0][1]["user_id"] == self.user.id
        assert call_args[0][1]["is_active"] is True

    @patch('services.session_service.cache_service')
    def test_deactivate_session(self, mock_cache, db_session):
        """Deactivate session successfully"""
        mock_request = Mock()
        mock_request.headers.get.return_value = "test-agent"

        # Configure mocks
        mock_cache.set_session = Mock(return_value=None)
        mock_cache.deactivate_session = Mock(return_value=None)

        _, refresh_token = generate_token_pair(
            self.user.id, "user", "deactivate-session-id"
        )

        # Create session
        create_session(
            db_session,
            "deactivate-session-id",
            self.user.id,
            refresh_token,
            mock_request
        )

        # Deactivate it
        result = deactivate_session(
            db_session, self.user.id, "deactivate-session-id"
        )

        assert result is True

        # Verify session is deactivated
        session = db_session.query(UserSession).filter_by(
            session_id="deactivate-session-id"
        ).first()
        assert session.is_active is False

        # Verify cache was called
        assert mock_cache.deactivate_session.call_count == 1
        assert mock_cache.deactivate_session.call_args[0][
                   0] == "deactivate-session-id"

    def test_deactivate_nonexistent_session(self, db_session):
        """Deactivate non-existent session returns False"""
        result = deactivate_session(
            db_session, self.user.id, "nonexistent-session"
        )

        assert result is False

    def test_validate_refresh_token_success(self):
        """Validate valid refresh token"""
        _, refresh_token = generate_token_pair(
            self.user.id, "user", "validate-session"
        )

        payload = validate_refresh_token(refresh_token)

        assert payload["user_id"] == self.user.id
        assert payload["session_id"] == "validate-session"
        assert payload["role"] == "user"

    def test_validate_refresh_token_invalid_type(self):
        """Validate token with wrong type fails"""
        access_token = generate_token(
            self.user.id, "access", {"role": "user", "session_id": "test"}
        )

        with pytest.raises(HTTPException) as exc_info:
            validate_refresh_token(access_token)

        assert exc_info.value.status_code == 401
        assert "Invalid token type" in str(exc_info.value.detail)

    def test_validate_refresh_token_malformed(self):
        """Validate malformed token fails"""
        with pytest.raises(HTTPException) as exc_info:
            validate_refresh_token("malformed-token")

        assert exc_info.value.status_code == 401

    @patch('services.session_service.cache_service')
    def test_get_active_session_from_cache(self, mock_cache, db_session):
        """Get active session from cache"""
        _, refresh_token = generate_token_pair(
            self.user.id, "user", "cache-session"
        )

        hashed_token = hash_refresh_token(refresh_token)

        # Mock cache to return session data
        mock_cache.get_session = Mock(
            return_value={
                "user_id": self.user.id,
                "refresh_token": hashed_token,
                "is_active": True,
                "device_info": "test-device"
            }
        )

        session = get_active_session(
            db_session, "cache-session", self.user.id, refresh_token
        )

        assert session is not None
        assert session["user_id"] == self.user.id
        assert session["is_active"] is True

        # Verify cache was checked
        assert mock_cache.get_session.call_count == 1

    @patch('services.session_service.cache_service')
    def test_get_active_session_token_mismatch(self, mock_cache, db_session):
        """Get active session fails with token mismatch"""
        _, refresh_token = generate_token_pair(
            self.user.id, "user", "mismatch-session"
        )

        # Mock cache to return session with different token hash
        mock_cache.get_session = Mock(
            return_value={
                "user_id": self.user.id,
                "refresh_token": "different-hash-value-12345",
                "is_active": True,
                "device_info": "test-device"
            }
        )

        with pytest.raises(HTTPException) as exc_info:
            get_active_session(
                db_session, "mismatch-session", self.user.id, refresh_token
            )

        assert exc_info.value.status_code == 401
        assert exc_info.value.detail == "Invalid refresh token"

    @patch('services.session_service.cache_service')
    def test_get_active_session_inactive(self, mock_cache, db_session):
        """Get inactive session fails"""
        mock_request = Mock()
        mock_request.headers.get.return_value = None

        _, refresh_token = generate_token_pair(
            self.user.id, "user", "inactive-session"
        )

        # Configure mocks
        mock_cache.set_session = Mock(return_value=None)
        mock_cache.deactivate_session = Mock(return_value=None)
        mock_cache.get_session = Mock(return_value=None)

        # Create and deactivate session
        create_session(
            db_session, "inactive-session", self.user.id,
            refresh_token, mock_request
        )
        deactivate_session(db_session, self.user.id, "inactive-session")

        # Try to get inactive session - cache returns None, so it checks DB
        with pytest.raises(HTTPException) as exc_info:
            get_active_session(
                db_session, "inactive-session", self.user.id, refresh_token
            )

        assert exc_info.value.status_code == 401
        assert "Invalid refresh token" in exc_info.value.detail or "revoked" in exc_info.value.detail
