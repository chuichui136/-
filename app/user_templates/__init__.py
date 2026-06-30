"""User template module placeholder for upcoming domain and API work."""
from app.user_templates.repository import (
    InMemoryUserTemplateRepository,
    UserTemplateNotFoundError,
    UserTemplateRepository,
)
from app.user_templates.schemas import (
    TemplateType,
    TemplateVariable,
    UserTemplate,
    UserTemplateCreate,
    UserTemplateRenderRequest,
    UserTemplateRenderResponse,
    UserTemplateUpdate,
)

__all__ = [
    "InMemoryUserTemplateRepository",
    "TemplateType",
    "TemplateVariable",
    "UserTemplate",
    "UserTemplateCreate",
    "UserTemplateNotFoundError",
    "UserTemplateRenderRequest",
    "UserTemplateRenderResponse",
    "UserTemplateRepository",
    "UserTemplateUpdate",
]
