from datetime import timedelta
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer

from app.auth.repository import InMemoryUserRepository, UserNotFoundError, UserRepository
from app.auth.schemas import User, UserCreate
from app.auth.security import InvalidAccessTokenError, decode_access_token
from app.core.config import Settings, get_settings

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/token")

_user_repository = InMemoryUserRepository(
    initial_users=[
        UserCreate(
            username="demo",
            email="demo@example.com",
            display_name="Demo User",
            password="demo-password",
        )
    ]
)


def get_user_repository() -> UserRepository:
    return _user_repository


UserRepositoryDependency = Annotated[
    UserRepository,
    Depends(get_user_repository),
]
SettingsDependency = Annotated[Settings, Depends(get_settings)]
TokenDependency = Annotated[str, Depends(oauth2_scheme)]


def get_current_user(
    token: TokenDependency,
    repository: UserRepositoryDependency,
    settings: SettingsDependency,
) -> User:
    try:
        user_id = decode_access_token(token, secret_key=settings.auth_secret_key)
        user = repository.get(user_id)
    except (InvalidAccessTokenError, UserNotFoundError) as exc:
        raise _authentication_error() from exc

    if not user.is_active:
        raise _authentication_error()
    return user


def access_token_expiry(settings: Settings) -> timedelta:
    return timedelta(minutes=settings.access_token_expire_minutes)


def _authentication_error() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail={"message": "invalid or missing bearer token"},
        headers={"WWW-Authenticate": "Bearer"},
    )
