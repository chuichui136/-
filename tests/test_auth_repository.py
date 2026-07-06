import pytest

from app.auth.repository import (
    InMemoryUserRepository,
    UserAlreadyExistsError,
    UserNotFoundError,
)
from app.auth.schemas import UserCreate


def make_user(**overrides: object) -> UserCreate:
    payload: dict[str, object] = {
        "username": "Ada",
        "email": "ADA@example.com",
        "display_name": "Ada Lovelace",
        "password": "correct-password",
    }
    payload.update(overrides)
    return UserCreate(**payload)


def test_user_repository_creates_and_authenticates_without_exposing_hash() -> None:
    repository = InMemoryUserRepository()

    created = repository.create(make_user())

    assert created.username == "ada"
    assert created.email == "ada@example.com"
    assert created.display_name == "Ada Lovelace"
    assert not hasattr(created, "password_hash")

    authenticated = repository.authenticate("ada", "correct-password")
    assert authenticated == created

    assert repository.authenticate("ada", "wrong-password") is None


def test_user_repository_rejects_duplicate_usernames() -> None:
    repository = InMemoryUserRepository([make_user()])

    with pytest.raises(UserAlreadyExistsError):
        repository.create(make_user(email="other@example.com"))


def test_user_repository_returns_copies_and_raises_for_missing_users() -> None:
    repository = InMemoryUserRepository([make_user()])
    user = repository.get_by_username("ada")

    fetched = repository.get(user.id)
    fetched.display_name = "Mutated locally"

    assert repository.get(user.id).display_name == "Ada Lovelace"

    with pytest.raises(UserNotFoundError):
        repository.get_by_username("missing")
