from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status

from app.auth.dependencies import UserRepositoryDependency
from app.auth.repository import UserNotFoundError
from app.rbac.dependencies import RBACRepositoryDependency, require_permission
from app.rbac.repository import (
    PermissionNotFoundError,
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

router = APIRouter(prefix="/rbac", tags=["rbac"])

RequireRoleManagement = Annotated[None, Depends(require_permission("roles:manage"))]
RequireUserManagement = Annotated[None, Depends(require_permission("users:manage"))]


@router.get(
    "/permissions",
    response_model=list[Permission],
    summary="List RBAC permissions",
)
def list_permissions(
    repository: RBACRepositoryDependency,
    _: RequireRoleManagement,
) -> list[Permission]:
    return repository.list_permissions()


@router.post(
    "/roles",
    response_model=Role,
    status_code=status.HTTP_201_CREATED,
    summary="Create an RBAC role",
)
def create_role(
    payload: RoleCreate,
    repository: RBACRepositoryDependency,
    _: RequireRoleManagement,
) -> Role:
    try:
        return repository.create_role(payload)
    except RoleAlreadyExistsError as exc:
        raise _role_conflict_error(exc.name) from exc
    except PermissionNotFoundError as exc:
        raise _permission_not_found_error(exc.permission_code) from exc


@router.get(
    "/roles",
    response_model=list[Role],
    summary="List RBAC roles",
)
def list_roles(
    repository: RBACRepositoryDependency,
    _: RequireRoleManagement,
) -> list[Role]:
    return repository.list_roles()


@router.get(
    "/roles/{role_id}",
    response_model=Role,
    summary="Get an RBAC role",
)
def get_role(
    role_id: UUID,
    repository: RBACRepositoryDependency,
    _: RequireRoleManagement,
) -> Role:
    try:
        return repository.get_role(role_id)
    except RoleNotFoundError as exc:
        raise _role_not_found_error(exc.role_id) from exc


@router.patch(
    "/roles/{role_id}",
    response_model=Role,
    summary="Update an RBAC role",
)
def update_role(
    role_id: UUID,
    payload: RoleUpdate,
    repository: RBACRepositoryDependency,
    _: RequireRoleManagement,
) -> Role:
    try:
        return repository.update_role(role_id, payload)
    except RoleNotFoundError as exc:
        raise _role_not_found_error(exc.role_id) from exc
    except RoleAlreadyExistsError as exc:
        raise _role_conflict_error(exc.name) from exc
    except PermissionNotFoundError as exc:
        raise _permission_not_found_error(exc.permission_code) from exc


@router.delete(
    "/roles/{role_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete an RBAC role",
)
def delete_role(
    role_id: UUID,
    repository: RBACRepositoryDependency,
    _: RequireRoleManagement,
) -> Response:
    try:
        repository.delete_role(role_id)
    except RoleNotFoundError as exc:
        raise _role_not_found_error(exc.role_id) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.put(
    "/roles/{role_id}/permissions",
    response_model=Role,
    summary="Replace an RBAC role's permissions",
)
def set_role_permissions(
    role_id: UUID,
    payload: RolePermissionsUpdate,
    repository: RBACRepositoryDependency,
    _: RequireRoleManagement,
) -> Role:
    try:
        return repository.set_role_permissions(role_id, payload)
    except RoleNotFoundError as exc:
        raise _role_not_found_error(exc.role_id) from exc
    except PermissionNotFoundError as exc:
        raise _permission_not_found_error(exc.permission_code) from exc


@router.get(
    "/users/{user_id}/roles",
    response_model=UserRolesResponse,
    summary="Get a user's RBAC roles",
)
def get_user_roles(
    user_id: UUID,
    user_repository: UserRepositoryDependency,
    rbac_repository: RBACRepositoryDependency,
    _: RequireUserManagement,
) -> UserRolesResponse:
    _ensure_user_exists(user_id, user_repository)
    return _user_roles_response(user_id, rbac_repository)


@router.post(
    "/users/{user_id}/roles/{role_id}",
    response_model=UserRoleAssignment,
    status_code=status.HTTP_201_CREATED,
    summary="Grant a role to a user",
)
def grant_user_role(
    user_id: UUID,
    role_id: UUID,
    user_repository: UserRepositoryDependency,
    rbac_repository: RBACRepositoryDependency,
    _: RequireUserManagement,
) -> UserRoleAssignment:
    _ensure_user_exists(user_id, user_repository)
    try:
        rbac_repository.assign_role(user_id, role_id)
    except RoleNotFoundError as exc:
        raise _role_not_found_error(exc.role_id) from exc
    return UserRoleAssignment(user_id=user_id, role_id=role_id)


@router.delete(
    "/users/{user_id}/roles/{role_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Remove a role from a user",
)
def remove_user_role(
    user_id: UUID,
    role_id: UUID,
    user_repository: UserRepositoryDependency,
    rbac_repository: RBACRepositoryDependency,
    _: RequireUserManagement,
) -> Response:
    _ensure_user_exists(user_id, user_repository)
    try:
        rbac_repository.remove_role(user_id, role_id)
    except RoleNotFoundError as exc:
        raise _role_not_found_error(exc.role_id) from exc
    except UserRoleNotFoundError as exc:
        raise _user_role_not_found_error(exc.user_id, exc.role_id) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _ensure_user_exists(user_id: UUID, repository: UserRepositoryDependency) -> None:
    try:
        repository.get(user_id)
    except UserNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"message": "user not found", "user_id": str(user_id)},
        ) from exc


def _user_roles_response(
    user_id: UUID,
    repository: RBACRepositoryDependency,
) -> UserRolesResponse:
    return UserRolesResponse(
        user_id=user_id,
        roles=repository.get_user_roles(user_id),
        permissions=repository.get_user_permissions(user_id),
    )


def _role_not_found_error(role_id: UUID) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail={"message": "role not found", "role_id": str(role_id)},
    )


def _permission_not_found_error(permission_code: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail={
            "message": "permission not found",
            "permission": permission_code,
        },
    )


def _role_conflict_error(name: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail={"message": "role already exists", "name": name},
    )


def _user_role_not_found_error(user_id: UUID, role_id: UUID) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail={
            "message": "user role assignment not found",
            "user_id": str(user_id),
            "role_id": str(role_id),
        },
    )
