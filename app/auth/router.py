from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.auth.dependencies import (
    SettingsDependency,
    UserRepositoryDependency,
    access_token_expiry,
    get_current_user,
)
from app.auth.schemas import AccessToken, LoginRequest, User
from app.auth.security import create_access_token

router = APIRouter(prefix="/auth", tags=["auth"])

CurrentUserDependency = Annotated[User, Depends(get_current_user)]


@router.post(
    "/token",
    response_model=AccessToken,
    summary="Log in and create a bearer access token",
)
def login(
    payload: LoginRequest,
    repository: UserRepositoryDependency,
    settings: SettingsDependency,
) -> AccessToken:
    user = repository.authenticate(payload.username, payload.password)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"message": "invalid username or password"},
            headers={"WWW-Authenticate": "Bearer"},
        )

    return AccessToken(
        access_token=create_access_token(
            subject=user.id,
            secret_key=settings.auth_secret_key,
            expires_delta=access_token_expiry(settings),
        )
    )


@router.get(
    "/me",
    response_model=User,
    summary="Get the current authenticated user",
)
def get_authenticated_user(current_user: CurrentUserDependency) -> User:
    return current_user
