from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import UTC, datetime
from threading import RLock
from uuid import UUID, uuid4

from app.auth.schemas import User, UserCreate
from app.auth.security import hash_password, verify_password


class UserNotFoundError(LookupError):
    def __init__(self, user_id: UUID) -> None:
        super().__init__(f"user not found: {user_id}")
        self.user_id = user_id


class UserAlreadyExistsError(ValueError):
    def __init__(self, username: str) -> None:
        super().__init__(f"user already exists: {username}")
        self.username = username


class _StoredUser(User):
    password_hash: str


class UserRepository(ABC):
    @abstractmethod
    def create(self, payload: UserCreate) -> User:
        raise NotImplementedError

    @abstractmethod
    def get(self, user_id: UUID) -> User:
        raise NotImplementedError

    @abstractmethod
    def get_by_username(self, username: str) -> User:
        raise NotImplementedError

    @abstractmethod
    def authenticate(self, username: str, password: str) -> User | None:
        raise NotImplementedError


class InMemoryUserRepository(UserRepository):
    def __init__(self, initial_users: list[UserCreate] | None = None) -> None:
        self._users: dict[UUID, _StoredUser] = {}
        self._usernames: dict[str, UUID] = {}
        self._lock = RLock()
        for user in initial_users or []:
            self.create(user)

    def create(self, payload: UserCreate) -> User:
        now = datetime.now(UTC)
        username = _normalize_username(payload.username)
        stored_user = _StoredUser(
            id=uuid4(),
            username=username,
            email=payload.email,
            display_name=payload.display_name,
            is_active=payload.is_active,
            created_at=now,
            updated_at=now,
            password_hash=hash_password(payload.password),
        )
        with self._lock:
            if username in self._usernames:
                raise UserAlreadyExistsError(username)
            self._users[stored_user.id] = stored_user
            self._usernames[username] = stored_user.id
        return _to_public_user(stored_user)

    def get(self, user_id: UUID) -> User:
        with self._lock:
            user = self._users.get(user_id)
        if user is None:
            raise UserNotFoundError(user_id)
        return _to_public_user(user)

    def get_by_username(self, username: str) -> User:
        with self._lock:
            user_id = self._usernames.get(_normalize_username(username))
            user = self._users.get(user_id) if user_id is not None else None
        if user is None:
            raise UserNotFoundError(UUID(int=0))
        return _to_public_user(user)

    def authenticate(self, username: str, password: str) -> User | None:
        with self._lock:
            user_id = self._usernames.get(_normalize_username(username))
            user = self._users.get(user_id) if user_id is not None else None
        if user is None or not user.is_active:
            return None
        if not verify_password(password, user.password_hash):
            return None
        return _to_public_user(user)


def _normalize_username(username: str) -> str:
    return username.strip().lower()


def _to_public_user(user: _StoredUser) -> User:
    public_data = user.model_dump(exclude={"password_hash"})
    return User(**public_data)
