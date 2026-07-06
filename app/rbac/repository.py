from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import UTC, datetime
from threading import RLock
from uuid import UUID, uuid4

from app.rbac.schemas import (
    Permission,
    PermissionCode,
    Role,
    RoleCreate,
    RolePermissionsUpdate,
    RoleUpdate,
)


USER_TEMPLATE_PERMISSIONS: tuple[PermissionCode, ...] = (
    "user_templates:create",
    "user_templates:read",
    "user_templates:update",
    "user_templates:delete",
    "user_templates:render",
)
ADMIN_PERMISSIONS: tuple[PermissionCode, ...] = (
    *USER_TEMPLATE_PERMISSIONS,
    "roles:manage",
    "users:manage",
)


class PermissionNotFoundError(LookupError):
    def __init__(self, permission_code: PermissionCode) -> None:
        super().__init__(f"permission not found: {permission_code}")
        self.permission_code = permission_code


class RoleNotFoundError(LookupError):
    def __init__(self, role_id: UUID) -> None:
        super().__init__(f"role not found: {role_id}")
        self.role_id = role_id


class RoleAlreadyExistsError(ValueError):
    def __init__(self, name: str) -> None:
        super().__init__(f"role already exists: {name}")
        self.name = name


class UserRoleNotFoundError(LookupError):
    def __init__(self, user_id: UUID, role_id: UUID) -> None:
        super().__init__(f"user role assignment not found: {user_id} {role_id}")
        self.user_id = user_id
        self.role_id = role_id


class RBACRepository(ABC):
    @abstractmethod
    def list_permissions(self) -> list[Permission]:
        raise NotImplementedError

    @abstractmethod
    def list_roles(self) -> list[Role]:
        raise NotImplementedError

    @abstractmethod
    def create_role(self, payload: RoleCreate) -> Role:
        raise NotImplementedError

    @abstractmethod
    def get_role(self, role_id: UUID) -> Role:
        raise NotImplementedError

    @abstractmethod
    def update_role(self, role_id: UUID, payload: RoleUpdate) -> Role:
        raise NotImplementedError

    @abstractmethod
    def delete_role(self, role_id: UUID) -> None:
        raise NotImplementedError

    @abstractmethod
    def set_role_permissions(
        self, role_id: UUID, payload: RolePermissionsUpdate
    ) -> Role:
        raise NotImplementedError

    @abstractmethod
    def get_user_roles(self, user_id: UUID) -> list[Role]:
        raise NotImplementedError

    @abstractmethod
    def assign_role(self, user_id: UUID, role_id: UUID) -> None:
        raise NotImplementedError

    @abstractmethod
    def remove_role(self, user_id: UUID, role_id: UUID) -> None:
        raise NotImplementedError

    @abstractmethod
    def get_user_permissions(self, user_id: UUID) -> list[PermissionCode]:
        raise NotImplementedError


class InMemoryRBACRepository(RBACRepository):
    def __init__(
        self,
        *,
        initial_permissions: list[Permission] | None = None,
        initial_roles: list[RoleCreate] | None = None,
    ) -> None:
        self._permissions: dict[PermissionCode, Permission] = {}
        self._roles: dict[UUID, Role] = {}
        self._role_names: dict[str, UUID] = {}
        self._user_roles: dict[UUID, set[UUID]] = {}
        self._lock = RLock()

        for permission in initial_permissions or _default_permissions():
            self._permissions[permission.code] = permission.model_copy(deep=True)
        for role in initial_roles or _default_roles():
            self.create_role(role)

    def list_permissions(self) -> list[Permission]:
        with self._lock:
            permissions = list(self._permissions.values())
        return [
            permission.model_copy(deep=True)
            for permission in sorted(permissions, key=lambda item: item.code)
        ]

    def list_roles(self) -> list[Role]:
        with self._lock:
            roles = list(self._roles.values())
        return [role.model_copy(deep=True) for role in sorted(roles, key=_role_key)]

    def create_role(self, payload: RoleCreate) -> Role:
        self._validate_permission_codes(payload.permission_codes)
        now = datetime.now(UTC)
        role = Role(
            id=uuid4(),
            name=payload.name,
            description=payload.description,
            permission_codes=payload.permission_codes,
            created_at=now,
            updated_at=now,
        )
        with self._lock:
            if role.name in self._role_names:
                raise RoleAlreadyExistsError(role.name)
            self._roles[role.id] = role
            self._role_names[role.name] = role.id
        return role.model_copy(deep=True)

    def get_role(self, role_id: UUID) -> Role:
        with self._lock:
            role = self._roles.get(role_id)
        if role is None:
            raise RoleNotFoundError(role_id)
        return role.model_copy(deep=True)

    def get_role_by_name(self, name: str) -> Role:
        normalized_name = name.strip().lower()
        with self._lock:
            role_id = self._role_names.get(normalized_name)
            role = self._roles.get(role_id) if role_id is not None else None
        if role is None:
            raise RoleNotFoundError(UUID(int=0))
        return role.model_copy(deep=True)

    def update_role(self, role_id: UUID, payload: RoleUpdate) -> Role:
        if payload.permission_codes is not None:
            self._validate_permission_codes(payload.permission_codes)

        with self._lock:
            existing = self._roles.get(role_id)
            if existing is None:
                raise RoleNotFoundError(role_id)

            new_name = payload.name if payload.name is not None else existing.name
            owner_id = self._role_names.get(new_name)
            if owner_id is not None and owner_id != role_id:
                raise RoleAlreadyExistsError(new_name)

            update_data = payload.model_dump(exclude_unset=True)
            updated = existing.model_copy(
                update={**update_data, "updated_at": datetime.now(UTC)},
                deep=True,
            )
            if updated.name != existing.name:
                del self._role_names[existing.name]
                self._role_names[updated.name] = role_id
            self._roles[role_id] = updated
        return updated.model_copy(deep=True)

    def delete_role(self, role_id: UUID) -> None:
        with self._lock:
            role = self._roles.pop(role_id, None)
            if role is None:
                raise RoleNotFoundError(role_id)
            del self._role_names[role.name]
            for assigned_roles in self._user_roles.values():
                assigned_roles.discard(role_id)

    def set_role_permissions(
        self, role_id: UUID, payload: RolePermissionsUpdate
    ) -> Role:
        return self.update_role(
            role_id,
            RoleUpdate(permission_codes=payload.permission_codes),
        )

    def get_user_roles(self, user_id: UUID) -> list[Role]:
        with self._lock:
            role_ids = set(self._user_roles.get(user_id, set()))
            roles = [self._roles[role_id] for role_id in role_ids if role_id in self._roles]
        return [role.model_copy(deep=True) for role in sorted(roles, key=_role_key)]

    def assign_role(self, user_id: UUID, role_id: UUID) -> None:
        with self._lock:
            if role_id not in self._roles:
                raise RoleNotFoundError(role_id)
            self._user_roles.setdefault(user_id, set()).add(role_id)

    def remove_role(self, user_id: UUID, role_id: UUID) -> None:
        with self._lock:
            if role_id not in self._roles:
                raise RoleNotFoundError(role_id)
            assigned_roles = self._user_roles.get(user_id)
            if assigned_roles is None or role_id not in assigned_roles:
                raise UserRoleNotFoundError(user_id, role_id)
            assigned_roles.remove(role_id)
            if not assigned_roles:
                del self._user_roles[user_id]

    def get_user_permissions(self, user_id: UUID) -> list[PermissionCode]:
        roles = self.get_user_roles(user_id)
        permission_codes = {
            permission_code
            for role in roles
            for permission_code in role.permission_codes
            if permission_code in self._permissions
        }
        return sorted(permission_codes)

    def _validate_permission_codes(self, permission_codes: list[PermissionCode]) -> None:
        missing_permissions = sorted(set(permission_codes) - set(self._permissions))
        if missing_permissions:
            raise PermissionNotFoundError(missing_permissions[0])


def _default_permissions() -> list[Permission]:
    permissions = [
        _permission("user_templates", "create", "Create user templates"),
        _permission("user_templates", "read", "Read user templates"),
        _permission("user_templates", "update", "Update user templates"),
        _permission("user_templates", "delete", "Delete user templates"),
        _permission("user_templates", "render", "Render user templates"),
        _permission("roles", "manage", "Manage RBAC roles and role permissions"),
        _permission("users", "manage", "Manage user role assignments"),
    ]
    return permissions


def _permission(resource: str, action: str, description: str) -> Permission:
    return Permission(
        code=f"{resource}:{action}",
        resource=resource,
        action=action,
        description=description,
    )


def _default_roles() -> list[RoleCreate]:
    return [
        RoleCreate(
            name="admin",
            description="Full administrative access",
            permission_codes=list(ADMIN_PERMISSIONS),
        ),
        RoleCreate(
            name="template_manager",
            description="Manage and render user templates",
            permission_codes=list(USER_TEMPLATE_PERMISSIONS),
        ),
        RoleCreate(
            name="template_viewer",
            description="Read and render user templates",
            permission_codes=["user_templates:read", "user_templates:render"],
        ),
    ]


def _role_key(role: Role) -> tuple[datetime, str]:
    return role.created_at, role.name
