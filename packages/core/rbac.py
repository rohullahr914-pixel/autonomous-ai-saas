from __future__ import annotations

from collections.abc import Iterable

from fastapi import HTTPException, status

from packages.core.models import UserRole


ROLE_PERMISSIONS: dict[UserRole, set[str]] = {
    UserRole.ADMIN: {
        "users:read",
        "users:write",
        "apikeys:read",
        "apikeys:write",
        "secrets:read",
        "secrets:write",
        "agents:run",
        "memory:read",
        "memory:write",
        "workflows:read",
        "workflows:write",
        "jobs:read",
        "analytics:read",
        "audit:read",
    },
    UserRole.OPERATOR: {
        "apikeys:read",
        "apikeys:write",
        "secrets:read",
        "secrets:write",
        "agents:run",
        "memory:read",
        "memory:write",
        "workflows:read",
        "workflows:write",
        "jobs:read",
        "analytics:read",
    },
    UserRole.VIEWER: {
        "apikeys:read",
        "agents:run",
        "memory:read",
        "workflows:read",
        "jobs:read",
        "analytics:read",
    },
}


def has_permission(role: UserRole, permission: str) -> bool:
    return permission in ROLE_PERMISSIONS[role]


def assert_permission(role: UserRole, permission: str) -> None:
    if not has_permission(role, permission):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Missing required permission: {permission}",
        )


def assert_any_permission(role: UserRole, permissions: Iterable[str]) -> None:
    if not any(has_permission(role, permission) for permission in permissions):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions.")

