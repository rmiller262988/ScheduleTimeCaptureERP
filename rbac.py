from fastapi import HTTPException

# Maps each role to the permissions it grants.
_ROLE_PERMISSIONS: dict[str, set[str]] = {
    "admin": {"read", "write", "approve", "export", "manage_users"},
    "manager": {"read", "write", "approve", "export"},
    "employee": {"read", "write"},
}


def require_permission(user, permission: str):
    role = str(getattr(user, "role", ""))
    granted = _ROLE_PERMISSIONS.get(role, set())
    if permission not in granted:
        raise HTTPException(status_code=403, detail="Forbidden")