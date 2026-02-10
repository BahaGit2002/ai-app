from authlib.integrations.starlette_client import OAuth
from core.config import Config
from .constants import OAuthProvider, OAUTH_PROVIDERS_CONFIG

oauth = OAuth()

def configure_oauth_provider(provider: OAuthProvider, client_id: str, client_secret: str) -> bool:
    if not client_id or not client_secret:
        return False

    config = OAUTH_PROVIDERS_CONFIG[provider]

    client_kwargs = {
        "scope": config["scope"],
        "token_endpoint_auth_method": config["token_auth_method"],
    }

    register_params = {
        "name": provider.value,
        "client_id": client_id,
        "client_secret": client_secret,
        "authorize_url": config["authorize_url"],
        "access_token_url": config["access_token_url"],
        "client_kwargs": client_kwargs
    }

    if provider == OAuthProvider.GOOGLE:
        if "userinfo_endpoint" in config:
            register_params["userinfo_endpoint"] = config["userinfo_endpoint"]
        if "jwks_uri" in config:
            register_params["jwks_uri"] = config["jwks_uri"]
        if "server_metadata_url" in config:
            register_params["server_metadata_url"] = config["server_metadata_url"]

    oauth.register(**register_params)
    return True

is_google_configured = configure_oauth_provider(
    OAuthProvider.GOOGLE,
    Config.GOOGLE_CLIENT_ID,
    Config.GOOGLE_CLIENT_SECRET
)

is_linkedin_configured = configure_oauth_provider(
    OAuthProvider.LINKEDIN,
    Config.LINKEDIN_CLIENT_ID,
    Config.LINKEDIN_CLIENT_SECRET
)

PROVIDER_STATUS = {
    OAuthProvider.GOOGLE: is_google_configured,
    OAuthProvider.LINKEDIN: is_linkedin_configured
}