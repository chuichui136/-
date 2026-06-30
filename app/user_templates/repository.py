from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import UTC, datetime
from threading import RLock
from uuid import UUID, uuid4

from app.user_templates.schemas import (
    UserTemplate,
    UserTemplateCreate,
    UserTemplateUpdate,
)


class UserTemplateNotFoundError(LookupError):
    def __init__(self, template_id: UUID) -> None:
        super().__init__(f"user template not found: {template_id}")
        self.template_id = template_id


class UserTemplateRepository(ABC):
    @abstractmethod
    def create(self, payload: UserTemplateCreate) -> UserTemplate:
        raise NotImplementedError

    @abstractmethod
    def list(self, *, include_inactive: bool = True) -> list[UserTemplate]:
        raise NotImplementedError

    @abstractmethod
    def get(self, template_id: UUID) -> UserTemplate:
        raise NotImplementedError

    @abstractmethod
    def update(
        self, template_id: UUID, payload: UserTemplateUpdate
    ) -> UserTemplate:
        raise NotImplementedError

    @abstractmethod
    def delete(self, template_id: UUID) -> None:
        raise NotImplementedError


class InMemoryUserTemplateRepository(UserTemplateRepository):
    def __init__(self, initial_templates: list[UserTemplate] | None = None) -> None:
        self._templates: dict[UUID, UserTemplate] = {}
        self._lock = RLock()
        for template in initial_templates or []:
            self._templates[template.id] = template.model_copy(deep=True)

    def create(self, payload: UserTemplateCreate) -> UserTemplate:
        now = datetime.now(UTC)
        template = UserTemplate(
            id=uuid4(),
            created_at=now,
            updated_at=now,
            **payload.model_dump(),
        )
        with self._lock:
            self._templates[template.id] = template
        return template.model_copy(deep=True)

    def list(self, *, include_inactive: bool = True) -> list[UserTemplate]:
        with self._lock:
            templates = [
                template
                for template in self._templates.values()
                if include_inactive or template.is_active
            ]
        return [
            template.model_copy(deep=True)
            for template in sorted(templates, key=lambda item: item.created_at)
        ]

    def get(self, template_id: UUID) -> UserTemplate:
        with self._lock:
            template = self._templates.get(template_id)
        if template is None:
            raise UserTemplateNotFoundError(template_id)
        return template.model_copy(deep=True)

    def update(
        self, template_id: UUID, payload: UserTemplateUpdate
    ) -> UserTemplate:
        update_data = payload.to_update_data()
        with self._lock:
            existing = self._templates.get(template_id)
            if existing is None:
                raise UserTemplateNotFoundError(template_id)
            updated = existing.model_copy(
                update={**update_data, "updated_at": datetime.now(UTC)},
                deep=True,
            )
            self._templates[template_id] = updated
        return updated.model_copy(deep=True)

    def delete(self, template_id: UUID) -> None:
        with self._lock:
            if template_id not in self._templates:
                raise UserTemplateNotFoundError(template_id)
            del self._templates[template_id]
