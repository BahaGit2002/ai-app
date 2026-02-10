import logging
import time
from urllib.parse import urlencode
from uuid import uuid4

import httpx
import traceback

from fastapi import HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from core.config import Config
from models.user import User, Role, UserBalance
from models.settings import Settings
from auth.jwt import generate_token, generate_token_pair
from auth.oauth_config import oauth
from authlib.jose import JsonWebKey, jwt
from auth.constants import OAuthProvider
from services.session_service import create_session

logger = logging.getLogger("oauth")


class OAuthService:
    """Сервис для обработки OAuth аутентификации"""

    @staticmethod
    async def process_callback(
        provider: OAuthProvider,
        request: Request,
        db: Session
    ):
        """
        Обработка OAuth callback

        Args:
            provider: OAuth провайдер
            request: FastAPI request
            db: Database session

        Returns:
            dict с данными пользователя и JWT токеном
        """
        try:

            oauth_client = getattr(oauth, provider.value)

            token = await OAuthService._get_access_token(
                oauth_client, request, provider,
                callback_name="google_callback" if provider == OAuthProvider.GOOGLE else "linkedin_callback"
            )

            user_info = await OAuthService._get_user_info(
                oauth_client,
                token,
                request,
                provider
            )

            user = await OAuthService._create_or_update_user(
                provider, user_info, db
            )

            session_id = str(uuid4())
            access_token, refresh_token = generate_token_pair(
                user.id, user.role.name, session_id
            )
            create_session(db, session_id, user.id, refresh_token, request)

            query_params = urlencode({
                "access_token": access_token,
                "refresh_token": refresh_token
            })
            redirect_url = f"{Config.FRONTEND_URL}/login?{query_params}"
            return RedirectResponse(url=redirect_url)

        except HTTPException:
            raise
        except Exception as e:
            import traceback
            traceback.print_exc()
            db.rollback()
            raise HTTPException(
                status_code=500,
                detail=f"Authentication error: {str(e)}"
            )

    @staticmethod
    async def _get_access_token(
        oauth_client, request: Request, provider: OAuthProvider,
        callback_name: str
    ) -> dict:
        try:
            code = request.query_params.get("code")
            if not code:
                logger.error("OAuth callback: missing 'code' parameter")
                raise HTTPException(
                    status_code=400, detail="No code in callback"
                )

            redirect_uri = str(request.url_for(callback_name))

            token_url = oauth_client.access_token_url
            data = {
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": redirect_uri,
                "client_id": oauth_client.client_id,
                "client_secret": oauth_client.client_secret,
            }

            async with httpx.AsyncClient() as client:
                response = await client.post(token_url, data=data)
                response.raise_for_status()
                token = response.json()

            print(f"DEBUG: Token received: {list(token.keys())}")
            return token

        except httpx.HTTPStatusError as e:
            error_body = e.response.json()
            logger.error(f"HTTP ERROR from {provider.value}: {error_body}")
            raise HTTPException(
                status_code=400,
                detail=f"Google OAuth error: {error_body.get('error_description', 'Unknown')}"
            )
        except Exception as e:
            logger.exception("Unexpected error in _get_access_token")
            traceback.print_exc()
            raise HTTPException(
                status_code=500, detail="Token exchange failed"
            )

    @staticmethod
    async def _validate_id_token_manual(id_token: str, client_id: str):
        try:
            jwks = JsonWebKey.fetch(
                "https://www.linkedin.com/oauth/openid/jwks"
            )
            claims = jwt.decode(id_token, jwks)

            if claims["iss"] != "https://www.linkedin.com":
                raise ValueError("Invalid iss")
            if client_id not in claims.get("aud", []):
                raise ValueError("Invalid aud")
            if claims["exp"] < time.time():
                raise ValueError("Token expired")

            print("DEBUG: ID Token validated manually")
            return claims

        except Exception as e:
            pass

    @staticmethod
    async def _get_user_info(
        oauth_client, token: dict, request: Request, provider: OAuthProvider
    ) -> dict:
        if provider == OAuthProvider.LINKEDIN:
            try:
                headers = {"Authorization": f"Bearer {token['access_token']}"}
                async with httpx.AsyncClient() as client:
                    resp = await client.get(
                        "https://api.linkedin.com/v2/userinfo", headers=headers
                    )
                    resp.raise_for_status()
                    data = resp.json()

                sub = data["sub"]
                user_info = {
                    "sub": f"linkedin|{sub}",
                    "email": data.get("email", ""),
                    "given_name": data.get("given_name", ""),
                    "family_name": data.get("family_name", ""),
                    "picture": data.get("picture"),
                    "email_verified": data.get("email_verified", False)
                }
                return user_info

            except Exception as e:
                raise HTTPException(
                    status_code=400, detail="Failed to fetch userinfo"
                )

        else:
            return await oauth_client.userinfo(token=token)

    @staticmethod
    async def _create_or_update_user(
        provider: OAuthProvider,
        user_info: dict,
        db: Session
    ) -> User:
        """Создание или обновление пользователя"""

        provider_id = user_info.get("sub")
        email = user_info.get("email")
        first_name = user_info.get("given_name", "")
        last_name = user_info.get("family_name", "")

        if not provider_id or not email:
            raise HTTPException(
                status_code=400,
                detail="Missing required user fields"
            )

        provider_field = f"{provider.value}_id"

        user = db.query(User).filter(
            getattr(User, provider_field) == provider_id
        ).first()

        if not user:
            user = db.query(User).filter_by(email=email).first()
            if user:
                setattr(user, provider_field, provider_id)
            else:
                user = OAuthService._create_new_user(
                    email=email,
                    provider_field=provider_field,
                    provider_id=provider_id,
                    first_name=first_name,
                    last_name=last_name,
                    db=db
                )

        db.commit()
        db.refresh(user)

        return user

    @staticmethod
    def _create_new_user(
        email: str,
        provider_field: str,
        provider_id: str,
        first_name: str,
        last_name: str,
        db: Session
    ) -> User:
        """Создание нового пользователя"""

        user_role = db.query(Role).filter_by(name="user").first()
        if not user_role:
            raise HTTPException(
                status_code=500,
                detail="Default role 'user' not found"
            )

        settings = db.query(Settings).first()
        initial_tokens = settings.initial_tokens if settings else 100

        user_data = {
            "email": email,
            provider_field: provider_id,
            "first_name": first_name,
            "last_name": last_name,
            "role_id": user_role.id,
            "is_active": True
        }

        user = User(**user_data)
        user.balance = UserBalance(tokens=initial_tokens, has_unlimited=False)
        db.add(user)

        return user

    @staticmethod
    async def process_connect(
        provider: OAuthProvider,
        request: Request,
        user: User,
        db: Session
    ):
        """
        Linking an OAuth account to an existing user (connect)
        """
        try:
            oauth_client = getattr(oauth, provider.value)

            token = await OAuthService._get_access_token(
                oauth_client, request, provider,
                callback_name="google_connect_callback" if provider == OAuthProvider.GOOGLE else "linkedin_connect_callback"
            )

            user_info = await OAuthService._get_user_info(
                oauth_client,
                token,
                request,
                provider
            )

            provider_id = user_info.get("sub")
            email = user_info.get("email")

            if not provider_id:
                raise HTTPException(
                    status_code=400, detail="Missing provider ID from OAuth"
                )

            provider_field = f"{provider.value}_id"
            existing_user = db.query(User).filter(
                getattr(User, provider_field) == provider_id
            ).first()

            if existing_user and existing_user.id != user.id:
                raise HTTPException(
                    status_code=400,
                    detail="This account is already connected to another user"
                )

            setattr(user, provider_field, provider_id)

            if not user.email and email:
                user.email = email
            if not user.first_name:
                user.first_name = user_info.get("given_name", "")
            if not user.last_name:
                user.last_name = user_info.get("family_name", "")

            db.commit()
            db.refresh(user)

            redirect_url = f"{Config.FRONTEND_URL}/profile"

            return RedirectResponse(url=redirect_url)

        except HTTPException:
            raise
        except Exception as e:
            logger.exception("Error in process_connect")
            db.rollback()
            raise HTTPException(
                status_code=500, detail=f"Connection failed: {str(e)}"
            )

    @staticmethod
    def get_settings(db: Session) -> Settings:
        """Получение настроек приложения"""
        settings = db.query(Settings).first()
        if not settings:
            settings = Settings()
        return settings
