from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.db.models import Membership

ROLE_PERMISSIONS: dict[str, set[str]] = {
    "owner": {
        "read",
        "upload",
        "map",
        "run",
        "investigate",
        "action_write",
        "export",
        "manage_members",
        "delete",
        "use_ai",
        "use_prediction",
        "use_simulation",
    },
    "analyst": {
        "read",
        "upload",
        "map",
        "run",
        "investigate",
        "action_write",
        "export",
        "use_ai",
        "use_prediction",
        "use_simulation",
    },
    "operations_manager": {
        "read",
        "run",
        "investigate",
        "action_write",
        "export",
        "use_ai",
        "use_prediction",
        "use_simulation",
    },
    "viewer": {"read"},
}


def can_perform(role: str, permission: str) -> bool:
    return permission in ROLE_PERMISSIONS.get(role, set())


def require_workspace(db: Session, workspace_id: str, actor_id: str, permission: str = "read") -> Membership:
    membership = db.query(Membership).filter_by(workspace_id=workspace_id, user_id=actor_id).first()
    if not membership:
        # Return 404 to prevent workspace ID enumeration across tenants.
        raise HTTPException(status_code=404, detail="Workspace or resource not found")
    if permission not in ROLE_PERMISSIONS.get(membership.role, set()):
        raise HTTPException(status_code=403, detail=f"Role '{membership.role}' lacks permission '{permission}'")
    return membership


def require_dataset_access(db: Session, dataset, actor_id: str, permission: str = "read") -> Membership:
    if not dataset or dataset.is_deleted:
        raise HTTPException(status_code=404, detail="Dataset not found")
    return require_workspace(db, dataset.workspace_id, actor_id, permission)
