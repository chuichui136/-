from datetime import UTC, datetime
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


PermissionCode = str


class Permission(BaseModel):
    code: PermissionCode = Field(
        min_length=3,
        max_length=120,
        pattern=r"^[a-z][a-z0-9_]*:[a-z][a-z0-9_]*$",
    )
    resource: str = Field(min_length=1, max_length=64)
    action: str = Field(min_length=1, max_length=64)
    description: str | None = Field(default=None, max_length=500)


class RoleBase(BaseModel):
    name: str = Field(min_length=1, max_length=64, pattern=r"^[a-z][a-z0-9_]*$")
    description: str | None = Field(default=None, max_length=500)
    permission_codes: list[PermissionCode] = Field(default_factory=list)

    @field_validator("name", mode="before")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        if isinstance(value, str):
            return value.strip().lower()
        return value

    @field_validator("permission_codes")
    @classmethod
    def validate_unique_permissions(
        cls, value: list[PermissionCode]
    ) -> list[PermissionCode]:
        if len(value) != len(set(value)):
            raise ValueError("permission_codes must be unique")
        return sorted(value)


class RoleCreate(RoleBase):
    pass


class RoleUpdate(BaseModel):
    name: str | None = Field(
        default=None,
        min_length=1,
        max_length=64,
        pattern=r"^[a-z][a-z0-9_]*$",
    )
    description: str | None = Field(default=None, max_length=500)
    permission_codes: list[PermissionCode] | None = None

    @field_validator("name", mode="before")
    @classmethod
    def normalize_name(cls, value: str | None) -> str | None:
        if isinstance(value, str):
            return value.strip().lower()
        return value

    @field_validator("permission_codes")
    @classmethod
    def validate_unique_permissions(
        cls, value: list[PermissionCode] | None
    ) -> list[PermissionCode] | None:
        if value is None:
            return value
        if len(value) != len(set(value)):
            raise ValueError("permission_codes must be unique")
        return sorted(value)


class RolePermissionsUpdate(BaseModel):
    permission_codes: list[PermissionCode] = Field(default_factory=list)

    @field_validator("permission_codes")
    @classmethod
    def validate_unique_permissions(
        cls, value: list[PermissionCode]
    ) -> list[PermissionCode]:
        if len(value) != len(set(value)):
            raise ValueError("permission_codes must be unique")
        return sorted(value)


class Role(RoleBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID = Field(default_factory=uuid4)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class UserRoleAssignment(BaseModel):
    user_id: UUID
    role_id: UUID


class UserRolesResponse(BaseModel):
    user_id: UUID
    roles: list[Role]
    permissions: list[PermissionCode]

    @model_validator(mode="after")
    def sort_permissions(self) -> "UserRolesResponse":
        self.permissions = sorted(set(self.permissions))
        return self
