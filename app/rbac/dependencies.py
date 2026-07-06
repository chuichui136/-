from typing import Annotated

from fastapi import Depends, HTTPException, status

from app.auth.dependencies import get_current_user, get_user_repository
from app.auth.repository import UserNotFoundError
from app.auth.schemas import User
from app.rbac.repository import InMemoryRBACRepository, RBACRepository
from app.rbac.schemas import PermissionCode

_repository = InMemoryRBACRepository()

try:
    _demo_user = get_user_repository().get_by_username("demo")
    _admin_role = _repository.get_role_by_name("admin")
    _repository.assign_role(_demo_user.id, _admin_role.id)
except UserNotFoundError:
    pass


def get_rbac_repository() -> RBACRepository:
    return _repository


RBACRepositoryDependency = Annotated[
    RBACRepository,
    Depends(get_rbac_repository),
]
CurrentUserDependency = Annotated[User, Depends(get_current_user)]


class PermissionChecker:
    def __init__(self, permission_code: PermissionCode) -> None:
        self.permission_code = permission_code

    def __call__(
        self,
        current_user: CurrentUserDependency,
        repository: RBACRepositoryDependency,
    ) -> None:
        if self.permission_code not in repository.get_user_permissions(current_user.id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={
                    "message": "permission denied",
                    "permission": self.permission_code,
                },
            )


def require_permission(permission_code: PermissionCode) -> PermissionChecker:
    return PermissionChecker(permission_code)
