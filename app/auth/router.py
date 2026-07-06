from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel

from app.auth.security import authenticate_user, token_for_username

router = APIRouter(prefix="/auth", tags=["auth"])


class LoginRequest(BaseModel):
    username: str
    password: str


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    permissions: list[str]


@router.post("/login", response_model=LoginResponse, summary="Log in")
def login(payload: LoginRequest) -> LoginResponse:
    principal = authenticate_user(payload.username, payload.password)
    if principal is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"message": "invalid username or password"},
            headers={"WWW-Authenticate": "Bearer"},
        )

    return LoginResponse(
        access_token=token_for_username(principal.username),
        role=principal.role,
        permissions=sorted(principal.permissions),
    )
