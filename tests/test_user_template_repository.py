from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.user_templates import (
    InMemoryUserTemplateRepository,
    TemplateType,
    TemplateVariable,
    UserTemplateCreate,
    UserTemplateNotFoundError,
    UserTemplateUpdate,
)


def make_template_payload(**overrides: object) -> UserTemplateCreate:
    payload = {
        "name": "Welcome email",
        "description": "A simple welcome message",
        "template_type": TemplateType.EMAIL,
        "content": "Hello {{ first_name }}",
        "variables": [
            TemplateVariable(
                name="first_name",
                description="Recipient first name",
                required=True,
            )
        ],
        "is_active": True,
    }
    payload.update(overrides)
    return UserTemplateCreate(**payload)


def test_repository_can_create_read_update_and_delete_template() -> None:
    repository = InMemoryUserTemplateRepository()

    created = repository.create(make_template_payload())
    fetched = repository.get(created.id)

    assert fetched.id == created.id
    assert fetched.name == "Welcome email"
    assert fetched.template_type is TemplateType.EMAIL
    assert fetched.variables[0].name == "first_name"

    updated = repository.update(
        created.id,
        UserTemplateUpdate(
            name="Updated welcome email",
            content="Hi {{ first_name }}",
            is_active=False,
        ),
    )

    assert updated.id == created.id
    assert updated.name == "Updated welcome email"
    assert updated.content == "Hi {{ first_name }}"
    assert updated.is_active is False
    assert updated.created_at == created.created_at
    assert updated.updated_at > created.updated_at

    assert repository.list(include_inactive=True) == [updated]
    assert repository.list(include_inactive=False) == []

    repository.delete(created.id)

    with pytest.raises(UserTemplateNotFoundError):
        repository.get(created.id)


def test_repository_raises_when_template_does_not_exist() -> None:
    repository = InMemoryUserTemplateRepository()
    missing_id = uuid4()

    with pytest.raises(UserTemplateNotFoundError):
        repository.get(missing_id)

    with pytest.raises(UserTemplateNotFoundError):
        repository.update(missing_id, UserTemplateUpdate(name="missing"))

    with pytest.raises(UserTemplateNotFoundError):
        repository.delete(missing_id)


def test_template_variable_names_must_be_valid_and_unique() -> None:
    with pytest.raises(ValidationError):
        TemplateVariable(name="first-name")

    with pytest.raises(ValidationError):
        make_template_payload(
            variables=[
                TemplateVariable(name="first_name"),
                TemplateVariable(name="first_name"),
            ]
        )

    with pytest.raises(ValidationError):
        UserTemplateUpdate(
            variables=[
                TemplateVariable(name="first_name"),
                TemplateVariable(name="first_name"),
            ]
        )


def test_repository_returns_copies_instead_of_mutable_internal_state() -> None:
    repository = InMemoryUserTemplateRepository()
    created = repository.create(make_template_payload())

    fetched = repository.get(created.id)
    fetched.name = "Mutated locally"
    fetched.variables[0].description = "Mutated locally"

    stored = repository.get(created.id)
    assert stored.name == "Welcome email"
    assert stored.variables[0].description == "Recipient first name"
