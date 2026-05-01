def can_access(user: dict, permission: str) -> bool:
    permissions = user.get("permissions", [])
    return permission in permissions