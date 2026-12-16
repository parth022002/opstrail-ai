from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from dataclasses import dataclass

from fastapi import Cookie, Depends, Header, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import settings

bearer = HTTPBearer(auto_error=False)

DEMO_PERSONAS: dict[str, dict[str, str]] = {
    "owner": {"user_id": "local-developer", "display_name": "Demo Owner", "default_role": "owner"},
    "analyst": {"user_id": "demo-analyst", "display_name": "Demo Process Analyst", "default_role": "analyst"},
    "operations_manager": {
        "user_id": "demo-ops-manager",
        "display_name": "Demo Ops Manager",
        "default_role": "operations_manager",
    },
    "viewer": {"user_id": "demo-viewer", "display_name": "Demo Executive Viewer", "default_role": "viewer"},
}


@dataclass(frozen=True)
class Actor:
    user_id: str
    auth_mode: str = "dev_token"
    display_name: str = "Local Developer"
    active_demo_role: str | None = None


def sign_session_payload(payload: dict) -> str:
    data = dict(payload)
    data.setdefault("exp", int(time.time()) + 86400)
    raw = base64.urlsafe_b64encode(json.dumps(data, separators=(",", ":")).encode("utf-8")).decode("ascii")
    sig = hmac.new(settings.SESSION_SECRET_KEY.encode("utf-8"), raw.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{raw}.{sig}"


def verify_session_token(token: str) -> dict | None:
    if "." not in token:
        return None
    raw, sig = token.rsplit(".", 1)
    expected = hmac.new(settings.SESSION_SECRET_KEY.encode("utf-8"), raw.encode("ascii"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, expected):
        return None
    try:
        payload = json.loads(base64.urlsafe_b64decode(raw.encode("ascii")).decode("utf-8"))
    except Exception:
        return None
    if int(payload.get("exp", 0)) < int(time.time()):
        return None
    return payload


def _verify_oidc_bearer(token: str) -> Actor:
    # Fail closed unless OIDC JWKS / issuer settings are explicitly configured and verified.
    if not settings.OIDC_JWKS_URL or not settings.OIDC_ISSUER:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="OIDC identity provider is not configured.",
        )
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="OIDC token verification requires configured provider signing keys.",
    )


async def get_current_actor(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    session_cookie: str | None = Cookie(default=None, alias=settings.SESSION_COOKIE_NAME),
    x_demo_role: str | None = Header(default=None, alias="X-Demo-Role"),
) -> Actor:
    if settings.APP_ENV.lower() == "production" or settings.AUTH_MODE == "oidc_jwks":
        if not credentials or credentials.scheme.lower() != "bearer":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication required",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return _verify_oidc_bearer(credentials.credentials)

    if settings.AUTH_MODE not in {"dev_token", "dev_session"}:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Identity provider is not configured.",
        )

    # 1. Check signed session cookie first if present
    if session_cookie:
        payload = verify_session_token(session_cookie)
        if payload and payload.get("user_id"):
            role = payload.get("demo_role")
            return Actor(
                user_id=str(payload["user_id"]),
                auth_mode="dev_session",
                display_name=str(payload.get("display_name", payload["user_id"])),
                active_demo_role=role,
            )

    # 2. Check signed bearer showcase/session token, or local development bearer token
    if not credentials or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )

    bearer_session = verify_session_token(credentials.credentials)
    if bearer_session and bearer_session.get("user_id"):
        return Actor(
            user_id=str(bearer_session["user_id"]),
            auth_mode="dev_session",
            display_name=str(bearer_session.get("display_name", bearer_session["user_id"])),
            active_demo_role=bearer_session.get("demo_role", "owner"),
        )

    if settings.AUTH_MODE != "dev_token" or credentials.credentials != settings.DEV_AUTH_TOKEN:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if x_demo_role and x_demo_role in DEMO_PERSONAS:
        persona = DEMO_PERSONAS[x_demo_role]
        return Actor(
            user_id=persona["user_id"],
            auth_mode="dev_token",
            display_name=persona["display_name"],
            active_demo_role=x_demo_role,
        )

    return Actor(user_id="local-developer", auth_mode="dev_token", display_name="Local Developer", active_demo_role="owner")


async def get_optional_actor(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    session_cookie: str | None = Cookie(default=None, alias=settings.SESSION_COOKIE_NAME),
    x_demo_role: str | None = Header(default=None, alias="X-Demo-Role"),
) -> Actor | None:
    """Resolve authenticated actor when available; return None for public guide queries."""
    try:
        return await get_current_actor(
            credentials=credentials,
            session_cookie=session_cookie,
            x_demo_role=x_demo_role,
        )
    except HTTPException:
        return None
