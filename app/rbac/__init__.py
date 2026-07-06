"""RBAC role, permission, and user-role assignment support."""

from app.rbac.dependencies import require_permission
from app.rbac.repository import (
    InMemoryRBACRepository,
    PermissionNotFoundError,
    RBACRepository,
    RoleAlreadyExistsError,
    RoleNotFoundError,
    UserRoleNotFoundError,
)
from app.rbac.schemas import (
    Permission,
    Role,
    RoleCreate,
    RolePermissionsUpdate,
    RoleUpdate,
    UserRoleAssignment,
    UserRolesResponse,
)

__all__ = [
    "InMemoryRBACRepository",
    "Permission",
    "PermissionNotFoundError",
    "RBACRepository",
    "Role",
    "RoleAlreadyExistsError",
    "RoleCreate",
    "RoleNotFoundError",
    "RolePermissionsUpdate",
    "RoleUpdate",
    "UserRoleAssignment",
    "UserRoleNotFoundError",
    "UserRolesResponse",
    "require_permission",
]
