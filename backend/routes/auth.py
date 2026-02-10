from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.orm import Session

from auth.constants import OAuthProvider
from auth.oauth_config import PROVIDER_STATUS, oauth
from db.database import pwd_context
from models.settings import Settings
from models.user import User, Role, UserBalance, Log
from auth.jwt import generate_token_pair, generate_token
from db.database import get_db
from core.auth import get_current_user
from schemas import RegisterRequest, LoginRequest, RefreshRequest
from services.oauth_service import OAuthService
from services.session_service import (
    create_session, deactivate_session, validate_refresh_token,
    get_active_session,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])


def check_provider_configured(provider: OAuthProvider):
    """Проверка что OAuth провайдер сконфигурирован"""
    if not PROVIDER_STATUS.get(provider):
        raise HTTPException(
            status_code=500,
            detail=f"{provider.value.capitalize()} OAuth not configured"
        )


def get_settings(db: Session = Depends(get_db)) -> Settings:
    """
    Retrieve application settings.
    """
    settings = db.query(Settings).first()
    if not settings:
        settings = Settings()
        # db.add(settings)
        # db.commit()
        # db.refresh(settings)
    return settings


@router.get("/google/login")
async def google_login(request: Request):
    """Инициация входа через Google"""
    check_provider_configured(OAuthProvider.GOOGLE)

    redirect_uri = str(request.url_for("google_callback"))
    return await oauth.google.authorize_redirect(request, redirect_uri)


@router.get("/google/callback")
async def google_callback(request: Request, db: Session = Depends(get_db)):
    """Callback для Google OAuth"""
    check_provider_configured(OAuthProvider.GOOGLE)
    return await OAuthService.process_callback(
        OAuthProvider.GOOGLE, request, db
    )


@router.get("/google/connect")
async def google_connect(
    request: Request,
    current_user: User = Depends(get_current_user)
):
    check_provider_configured(OAuthProvider.GOOGLE)

    state = f"connect:{current_user.id}"
    redirect_uri = str(request.url_for("google_connect_callback"))

    auth_url = await oauth.google.create_authorization_url(
        redirect_uri=redirect_uri,
        state=state,
        scope="openid email profile"
    )

    return {"url": auth_url["url"], "state": state}


@router.get("/google/connect/callback")
async def google_connect_callback(
    request: Request,
    db: Session = Depends(get_db)
):
    check_provider_configured(OAuthProvider.GOOGLE)

    state = request.query_params.get("state", "")
    if not state.startswith("connect:"):
        raise HTTPException(status_code=400, detail="Invalid state")

    try:
        user_id = int(state.split(":")[1])
    except (ValueError, IndexError):
        raise HTTPException(status_code=400, detail="Invalid user ID")

    user = db.query(User).get(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    return await OAuthService.process_connect(
        OAuthProvider.GOOGLE,
        request,
        user,
        db
    )


@router.get("/linkedin/connect")
async def linkedin_connect(
    request: Request,
    current_user: User = Depends(get_current_user)
):
    check_provider_configured(OAuthProvider.LINKEDIN)

    state = f"connect:{current_user.id}"
    redirect_uri = str(request.url_for("linkedin_connect_callback"))

    auth_url = await oauth.linkedin.create_authorization_url(
        redirect_uri=redirect_uri,
        state=state,
    )

    return {"url": auth_url["url"], "state": state}


@router.get("/linkedin/connect/callback", name="linkedin_connect_callback")
async def linkedin_connect_callback(
    request: Request,
    db: Session = Depends(get_db)
):
    check_provider_configured(OAuthProvider.LINKEDIN)

    state = request.query_params.get("state", "")
    if not state.startswith("connect:"):
        raise HTTPException(status_code=400, detail="Invalid state parameter")

    try:
        user_id = int(state.split(":")[1])
    except (ValueError, IndexError):
        raise HTTPException(status_code=400, detail="Invalid user ID in state")

    user = db.query(User).get(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    return await OAuthService.process_connect(
        OAuthProvider.LINKEDIN,
        request,
        user,
        db
    )


@router.get("/linkedin/login")
async def linkedin_login(request: Request):
    """Инициация входа через LinkedIn"""
    check_provider_configured(OAuthProvider.LINKEDIN)

    redirect_uri = str(request.url_for("linkedin_callback"))
    return await oauth.linkedin.authorize_redirect(request, redirect_uri)


@router.get("/linkedin/callback")
async def linkedin_callback(request: Request, db: Session = Depends(get_db)):
    """Callback для LinkedIn OAuth"""
    check_provider_configured(OAuthProvider.LINKEDIN)
    return await OAuthService.process_callback(
        OAuthProvider.LINKEDIN, request, db
    )


@router.post(
    "/register", status_code=status.HTTP_201_CREATED,
    summary="Register a new user"
)
def register(
    request: Request, data: RegisterRequest, db: Session = Depends(get_db)
):
    """
    Register a new user.
    """
    try:
        if not all(
                [data.email, data.password, data.confirmPassword,
                 data.first_name, data.last_name,
                 data.about, data.phone]
        ):
            raise HTTPException(status_code=400, detail="Заполните все поля")

        if data.password != data.confirmPassword:
            raise HTTPException(status_code=400, detail="Пароли не совпадают")

        existing_user = db.query(User).filter_by(email=data.email).first()
        if existing_user:
            raise HTTPException(
                status_code=400,
                detail="Пользователь с таким email уже существует"
            )

        admin_role = db.query(Role).filter_by(name="admin").first()
        if not admin_role:
            raise HTTPException(
                status_code=500, detail="Роль 'admin' не найдена"
            )
        user_role = db.query(Role).filter_by(name="user").first()
        if not user_role:
            raise HTTPException(
                status_code=500, detail="Роль 'user' не найдена"
            )

        # Первая регистрация всегда для администратора
        role_id = admin_role.id if db.query(
            User
        ).count() == 0 else user_role.id

        hashed_password = pwd_context.hash(data.password)

        new_user = User(
            email=data.email,
            password=hashed_password,
            first_name=data.first_name,
            last_name=data.last_name,
            middle_name=data.middle_name,
            about=data.about,
            phone=data.phone,
            role_id=role_id
        )

        settings = get_settings(db)
        initial_tokens = settings.initial_tokens if settings else 100
        new_user.balance = UserBalance(
            tokens=initial_tokens, has_unlimited=False
        )

        try:
            db.add(new_user)
            db.commit()
            db.refresh(new_user)
        except Exception as e:
            db.rollback()
            raise HTTPException(
                status_code=500,
                detail=f"Ошибка при сохранении пользователя: {str(e)}"
            )

        session_id = str(uuid4())
        access_token, refresh_token = generate_token_pair(
            new_user.id, new_user.role.name, session_id
        )
        create_session(db, session_id, new_user.id, refresh_token, request)

        return {
            "message": "Регистрация успешна",
            "access_token": access_token,
            "refresh_token": refresh_token,
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/login", summary="Login a user")
def login(request: Request, data: LoginRequest, db: Session = Depends(get_db)):
    if not data.email or not data.password:
        raise HTTPException(
            status_code=400, detail="Email и пароль обязательны"
        )

    user = db.query(User).filter_by(email=data.email).first()
    if not user or not pwd_context.verify(data.password, user.password):
        raise HTTPException(
            status_code=401, detail="Неверный email или пароль"
        )

    if user.password is None:
        raise HTTPException(
            status_code=401,
            detail="Этот пользователь зарегистрирован через Google"
        )

    session_id = str(uuid4())
    access_token, refresh_token = generate_token_pair(
        user.id, user.role.name, session_id
    )
    create_session(db, session_id, user.id, refresh_token, request)

    log = Log(
        user_id=user.id,
        action="login",
        source="user_action",
        details=f"User {user.id} logged in"
    )
    db.add(log)
    db.commit()
    return {
        "message": "Вход выполнен успешно",
        "access_token": access_token,
        "refresh_token": refresh_token,
    }


@router.post("/refresh")
def refresh_access(
    body: RefreshRequest,
    db: Session = Depends(get_db),
):
    payload = validate_refresh_token(body.refresh_token)

    get_active_session(
        db=db,
        session_id=payload["session_id"],
        user_id=payload["user_id"],
        refresh_token=body.refresh_token
    )

    new_access = generate_token(
        user_id=payload["user_id"],
        token_type="access",
        extra_claims={"role": payload["role"], "session_id": payload["session_id"]}
    )

    return {"access_token": new_access}


@router.post("/logout", summary="Logout the current user")
def logout(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    session_id = getattr(request.state, "session_id", None)
    if not session_id:
        raise HTTPException(status_code=400, detail="Session ID missing")

    deactivated = deactivate_session(db, current_user.id, session_id)
    if not deactivated:
        raise HTTPException(
            status_code=404, detail="Session not found or already deactivated"
        )

    return {"message": "Вы успешно разлогинились"}
