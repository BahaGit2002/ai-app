from enum import Enum
from typing import Dict, Any


class OAuthProvider(Enum):
    GOOGLE = "google"
    LINKEDIN = "linkedin"


OAUTH_PROVIDERS_CONFIG: Dict[OAuthProvider, Dict[str, Any]] = {
    OAuthProvider.GOOGLE: {
        "authorize_url": "https://accounts.google.com/o/oauth2/auth",
        "access_token_url": "https://oauth2.googleapis.com/token",
        "userinfo_endpoint": "https://openidconnect.googleapis.com/v1/userinfo",
        "scope": "openid email profile",
        "token_auth_method": "client_secret_basic",
        "jwks_uri": "https://www.googleapis.com/oauth2/v3/certs",
        "server_metadata_url": "https://accounts.google.com/.well-known/openid-configuration"
    },
    OAuthProvider.LINKEDIN: {
        "authorize_url": "https://www.linkedin.com/oauth/v2/authorization",
        "access_token_url": "https://www.linkedin.com/oauth/v2/accessToken",
        "scope": "openid profile email",
        "token_auth_method": "client_secret_post",
    }
}
