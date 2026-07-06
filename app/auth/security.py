from collections.abc import Callable
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel


USER_TEMPLATE_PERMISSIONS = frozenset(
    {
        "user_templates:create",
        "user_templates:read",
        "user_templates:update",
        "user_templates:delete",
        "user_templates:render",
    }
)

ROLE_PERMISSIONS: dict[str, frozenset[str]] = {
    "template_admin": USER_TEMPLATE_PERMISSIONS,
    "template_editor": frozenset(
        {
            "user_templates:create",
            "user_templates:read",
            "user_templates:update",
            "user_templates:render",
        }
    ),
    "template_viewer": frozenset({"user_templates:read"}),
}


class Principal(BaseModel):
    username: str
    role: str
    permissions: frozenset[str]


class DemoUser(BaseModel):
    username: str
    password: str
    token: str
    role: str


DEMO_USERS: dict[str, DemoUser] = {
    "admin": DemoUser(
        username="admin",
        password="admin-password",
        token="admin-token",
        role="template_admin",
    ),
    "editor": DemoUser(
        username="editor",
        password="editor-password",
        token="editor-token",
        role="template_editor",
    ),
    "viewer": DemoUser(
        username="viewer",
        password="viewer-password",
        token="viewer-token",
        role="template_viewer",
    ),
}

_users_by_token = {user.token: user for user in DEMO_USERS.values()}
_bearer_scheme = HTTPBearer(auto_error=False)


def authenticate_user(username: str, password: str) -> Principal | None:
    user = DEMO_USERS.get(username)
    if user is None or user.password != password:
        return None
    return _principal_from_user(user)


def token_for_username(username: str) -> str:
    return DEMO_USERS[username].token


def require_permission(permission: str) -> Callable[..., Principal]:
    def dependency(
        credentials: Annotated[
            HTTPAuthorizationCredentials | None,
            Depends(_bearer_scheme),
        ],
    ) -> Principal:
        if credentials is None:
            raise _unauthorized_error("missing bearer token")
        if credentials.scheme.lower() != "bearer":
            raise _unauthorized_error("unsupported authentication scheme")

        user = _users_by_token.get(credentials.credentials)
        if user is None:
            raise _unauthorized_error("invalid bearer token")

        principal = _principal_from_user(user)
        if permission not in principal.permissions:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={"message": "permission denied", "permission": permission},
            )
        return principal

    return dependency


def _principal_from_user(user: DemoUser) -> Principal:
    return Principal(
        username=user.username,
        role=user.role,
        permissions=ROLE_PERMISSIONS[user.role],
    )


def _unauthorized_error(message: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail={"message": message},
        headers={"WWW-Authenticate": "Bearer"},
    )
