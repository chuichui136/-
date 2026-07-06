from uuid import uuid4

import pytest

from app.rbac.repository import (
    InMemoryRBACRepository,
    PermissionNotFoundError,
    RoleNotFoundError,
    UserRoleNotFoundError,
)
from app.rbac.schemas import RoleCreate, RolePermissionsUpdate, RoleUpdate


def test_repository_seeds_expected_permissions_and_roles() -> None:
    repository = InMemoryRBACRepository()

    permission_codes = {permission.code for permission in repository.list_permissions()}
    role_names = {role.name for role in repository.list_roles()}

    assert permission_codes == {
        "user_templates:create",
        "user_templates:read",
        "user_templates:update",
        "user_templates:delete",
        "user_templates:render",
        "roles:manage",
        "users:manage",
    }
    assert {"admin", "template_manager", "template_viewer"} <= role_names


def test_user_permissions_are_merged_from_multiple_roles() -> None:
    repository = InMemoryRBACRepository()
    user_id = uuid4()
    reader = repository.create_role(
        RoleCreate(name="reader", permission_codes=["user_templates:read"])
    )
    renderer = repository.create_role(
        RoleCreate(name="renderer", permission_codes=["user_templates:render"])
    )

    repository.assign_role(user_id, reader.id)
    repository.assign_role(user_id, renderer.id)

    assert repository.get_user_permissions(user_id) == [
        "user_templates:read",
        "user_templates:render",
    ]


def test_updating_role_permissions_changes_effective_authorization() -> None:
    repository = InMemoryRBACRepository()
    user_id = uuid4()
    role = repository.create_role(
        RoleCreate(name="custom", permission_codes=["user_templates:read"])
    )
    repository.assign_role(user_id, role.id)

    updated = repository.set_role_permissions(
        role.id,
        RolePermissionsUpdate(permission_codes=["user_templates:render"]),
    )

    assert updated.permission_codes == ["user_templates:render"]
    assert repository.get_user_permissions(user_id) == ["user_templates:render"]


def test_deleting_role_removes_user_assignments_without_orphans() -> None:
    repository = InMemoryRBACRepository()
    user_id = uuid4()
    role = repository.create_role(
        RoleCreate(name="temporary", permission_codes=["user_templates:read"])
    )
    repository.assign_role(user_id, role.id)

    repository.delete_role(role.id)

    assert repository.get_user_roles(user_id) == []
    assert repository.get_user_permissions(user_id) == []
    with pytest.raises(RoleNotFoundError):
        repository.get_role(role.id)


def test_repository_validates_permissions_and_user_role_removal() -> None:
    repository = InMemoryRBACRepository()
    role = repository.get_role_by_name("template_viewer")
    user_id = uuid4()

    with pytest.raises(PermissionNotFoundError):
        repository.create_role(
            RoleCreate(name="broken", permission_codes=["missing:permission"])
        )

    with pytest.raises(UserRoleNotFoundError):
        repository.remove_role(user_id, role.id)

    updated = repository.update_role(role.id, RoleUpdate(name="template_reader"))
    assert updated.name == "template_reader"
