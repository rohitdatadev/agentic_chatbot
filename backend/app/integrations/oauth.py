import secrets
import time
from dataclasses import dataclass
from typing import Optional
from urllib.parse import urlencode

import httpx

from app.config import settings

_STATE_TTL_SECONDS = 600
_pending_states: dict[str, tuple[str, float]] = {}


@dataclass(frozen=True)
class OAuthProviderConfig:
    provider: str
    extension_id: str
    authorize_url: str
    token_url: str
    scopes: str
    token_env_key: str
    extra_auth_params: dict[str, str]
    callback_provider: Optional[str] = None

    def get_credentials(self) -> tuple[str, str]:
        if self.provider == "github":
            return settings.GITHUB_CLIENT_ID, settings.GITHUB_CLIENT_SECRET
        if self.provider in ("google", "gmail", "gdrive", "gcalendar"):
            return settings.GOOGLE_OAUTH_CLIENT_ID, settings.GOOGLE_OAUTH_CLIENT_SECRET
        return "", ""

    def is_configured(self) -> bool:
        cid, csec = self.get_credentials()
        return bool(cid and csec)


_GOOGLE_BASE_SCOPES = "openid email profile"

OAUTH_PROVIDERS: dict[str, OAuthProviderConfig] = {
    "github": OAuthProviderConfig(
        provider="github",
        extension_id="github",
        authorize_url="https://github.com/login/oauth/authorize",
        token_url="https://github.com/login/oauth/access_token",
        scopes="repo read:user",
        token_env_key="GITHUB_PERSONAL_ACCESS_TOKEN",
        extra_auth_params={},
    ),
    "gmail": OAuthProviderConfig(
        provider="gmail",
        extension_id="gmail",
        authorize_url="https://accounts.google.com/o/oauth2/v2/auth",
        token_url="https://oauth2.googleapis.com/token",
        scopes=(
            f"{_GOOGLE_BASE_SCOPES} "
            "https://www.googleapis.com/auth/gmail.modify "
            "https://www.googleapis.com/auth/gmail.readonly "
            "https://www.googleapis.com/auth/gmail.send "
            "https://www.googleapis.com/auth/gmail.compose"
        ),
        token_env_key="GOOGLE_OAUTH_ACCESS_TOKEN",
        extra_auth_params={"access_type": "offline", "prompt": "consent"},
        callback_provider="google",
    ),
    "gdrive": OAuthProviderConfig(
        provider="gdrive",
        extension_id="gdrive",
        authorize_url="https://accounts.google.com/o/oauth2/v2/auth",
        token_url="https://oauth2.googleapis.com/token",
        scopes=(
            f"{_GOOGLE_BASE_SCOPES} "
            "https://www.googleapis.com/auth/drive.readonly "
            "https://www.googleapis.com/auth/drive.file"
        ),
        token_env_key="GOOGLE_OAUTH_ACCESS_TOKEN",
        extra_auth_params={"access_type": "offline", "prompt": "consent"},
        callback_provider="google",
    ),
    "gcalendar": OAuthProviderConfig(
        provider="gcalendar",
        extension_id="gcalendar",
        authorize_url="https://accounts.google.com/o/oauth2/v2/auth",
        token_url="https://oauth2.googleapis.com/token",
        scopes=(
            f"{_GOOGLE_BASE_SCOPES} "
            "https://www.googleapis.com/auth/calendar.readonly "
            "https://www.googleapis.com/auth/calendar.events"
        ),
        token_env_key="GOOGLE_OAUTH_ACCESS_TOKEN",
        extra_auth_params={"access_type": "offline", "prompt": "consent"},
        callback_provider="google",
    ),
}


def get_oauth_provider(provider: str) -> Optional[OAuthProviderConfig]:
    return OAUTH_PROVIDERS.get(provider.lower())


def get_redirect_uri(cfg_or_provider: OAuthProviderConfig | str) -> str:
    if isinstance(cfg_or_provider, OAuthProviderConfig):
        cb = cfg_or_provider.callback_provider or cfg_or_provider.provider
    else:
        cb = cfg_or_provider
    return f"{settings.OAUTH_REDIRECT_BASE}/api/integrations/{cb}/oauth/callback"


def create_oauth_state(provider: str) -> str:
    now = time.time()
    expired = [k for k, (_, ts) in _pending_states.items() if now - ts > _STATE_TTL_SECONDS]
    for k in expired:
        _pending_states.pop(k, None)

    state = secrets.token_urlsafe(32)
    _pending_states[state] = (provider, now)
    return state


def consume_oauth_state(state: str, callback_provider: str) -> Optional[OAuthProviderConfig]:
    """Verifies CSRF state and returns the originating OAuthProviderConfig."""
    entry = _pending_states.pop(state, None)
    if not entry:
        return None
    saved_provider, created_at = entry
    if (time.time() - created_at) > _STATE_TTL_SECONDS:
        return None
    cfg = get_oauth_provider(saved_provider)
    if not cfg:
        return None
    expected_cb = cfg.callback_provider or cfg.provider
    if expected_cb != callback_provider:
        return None
    return cfg


def verify_oauth_state(state: str, provider: str) -> bool:
    return consume_oauth_state(state, provider) is not None


def build_authorize_url(cfg: OAuthProviderConfig) -> str:
    client_id, _ = cfg.get_credentials()
    state = create_oauth_state(cfg.provider)
    params = {
        "client_id": client_id,
        "redirect_uri": get_redirect_uri(cfg),
        "scope": cfg.scopes,
        "state": state,
        "response_type": "code",
        **cfg.extra_auth_params,
    }
    return f"{cfg.authorize_url}?{urlencode(params)}"


async def exchange_code_for_token(cfg: OAuthProviderConfig, code: str) -> dict[str, str]:
    client_id, client_secret = cfg.get_credentials()
    payload = {
        "client_id": client_id,
        "client_secret": client_secret,
        "code": code,
        "redirect_uri": get_redirect_uri(cfg),
    }
    if (cfg.callback_provider or cfg.provider) == "google":
        payload["grant_type"] = "authorization_code"

    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.post(
            cfg.token_url,
            data=payload,
            headers={"Accept": "application/json"},
        )
        resp.raise_for_status()
        data = resp.json()

    if "error" in data:
        raise ValueError(data.get("error_description") or data["error"])

    access_token = data.get("access_token")
    if not access_token:
        raise ValueError("OAuth provider did not return an access_token.")

    env_cfg = {cfg.token_env_key: access_token}
    if data.get("refresh_token"):
        env_cfg["GOOGLE_OAUTH_REFRESH_TOKEN" if (cfg.callback_provider or cfg.provider) == "google" else f"{cfg.provider.upper()}_OAUTH_REFRESH_TOKEN"] = data["refresh_token"]
    return env_cfg
