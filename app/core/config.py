from functools import lru_cache
from os import getenv

from pydantic import BaseModel, Field


class Settings(BaseModel):
    app_name: str = Field(default="User Template API")
    app_env: str = Field(default="local")
    app_version: str = Field(default="0.1.0")
    api_v1_prefix: str = Field(default="/api/v1")
    auth_secret_key: str = Field(default="local-development-secret-key")
    access_token_expire_minutes: int = Field(default=30, gt=0)


@lru_cache
def get_settings() -> Settings:
    return Settings(
        app_name=getenv("APP_NAME", "User Template API"),
        app_env=getenv("APP_ENV", "local"),
        app_version=getenv("APP_VERSION", "0.1.0"),
        api_v1_prefix=getenv("API_V1_PREFIX", "/api/v1"),
        auth_secret_key=getenv("AUTH_SECRET_KEY", "local-development-secret-key"),
        access_token_expire_minutes=int(getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30")),
    )
