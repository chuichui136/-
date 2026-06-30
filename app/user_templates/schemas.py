from datetime import UTC, datetime
from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class TemplateType(StrEnum):
    TEXT = "text"
    EMAIL = "email"
    MARKDOWN = "markdown"


class TemplateVariable(BaseModel):
    name: str = Field(min_length=1, max_length=64, pattern=r"^[A-Za-z_][A-Za-z0-9_]*$")
    description: str | None = Field(default=None, max_length=500)
    required: bool = True
    default: str | int | float | bool | None = None

    @field_validator("name", mode="before")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        if isinstance(value, str):
            return value.strip()
        return value


class UserTemplateBase(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=1000)
    template_type: TemplateType = TemplateType.TEXT
    content: str = Field(min_length=1, max_length=10000)
    variables: list[TemplateVariable] = Field(default_factory=list)
    is_active: bool = True

    @field_validator("name", "content", mode="before")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        if isinstance(value, str):
            return value.strip()
        return value

    @model_validator(mode="after")
    def validate_unique_variables(self) -> "UserTemplateBase":
        variable_names = [variable.name for variable in self.variables]
        if len(variable_names) != len(set(variable_names)):
            raise ValueError("variables must have unique names")
        return self


class UserTemplateCreate(UserTemplateBase):
    pass


class UserTemplateUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=1000)
    template_type: TemplateType | None = None
    content: str | None = Field(default=None, min_length=1, max_length=10000)
    variables: list[TemplateVariable] | None = None
    is_active: bool | None = None

    @field_validator("name", "content", mode="before")
    @classmethod
    def strip_optional_text(cls, value: str | None) -> str | None:
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("variables")
    @classmethod
    def validate_unique_variables(
        cls, value: list[TemplateVariable] | None
    ) -> list[TemplateVariable] | None:
        if value is None:
            return value
        variable_names = [variable.name for variable in value]
        if len(variable_names) != len(set(variable_names)):
            raise ValueError("variables must have unique names")
        return value

    def to_update_data(self) -> dict[str, Any]:
        return self.model_dump(exclude_unset=True)


class UserTemplate(UserTemplateBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID = Field(default_factory=uuid4)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


TemplateValue = str | int | float | bool | None


class UserTemplateRenderRequest(BaseModel):
    variables: dict[str, TemplateValue] = Field(default_factory=dict)


class UserTemplateRenderResponse(BaseModel):
    template_id: UUID
    rendered_content: str
    variables: dict[str, TemplateValue]
