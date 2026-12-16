"""Identity, session/OIDC verification, and tenant RBAC authorization boundary."""

from app.core.auth import (
    DEMO_PERSONAS,
    Actor,
    get_current_actor,
    sign_session_payload,
    verify_session_token,
)
from app.core.permissions import (
    ROLE_PERMISSIONS,
    can_perform,
    require_dataset_access,
    require_workspace,
)

__all__ = [
    "Actor",
    "DEMO_PERSONAS",
    "ROLE_PERMISSIONS",
    "can_perform",
    "get_current_actor",
    "require_dataset_access",
    "require_workspace",
    "sign_session_payload",
    "verify_session_token",
]
