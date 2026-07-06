from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.auth.dependencies import get_user_repository
from app.auth.repository import InMemoryUserRepository
from app.auth.schemas import UserCreate
from app.main import app


@pytest.fixture
def client() -> Iterator[TestClient]:
    repository = InMemoryUserRepository(
        initial_users=[
            UserCreate(
                username="ada",
                email="ada@example.com",
                display_name="Ada Lovelace",
                password="correct-password",
            )
        ]
    )
    app.dependency_overrides[get_user_repository] = lambda: repository
    yield TestClient(app)
    app.dependency_overrides.clear()


def login(client: TestClient) -> str:
    response = client.post(
        "/api/v1/auth/token",
        json={"username": "ada", "password": "correct-password"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert isinstance(body["access_token"], str)
    return str(body["access_token"])


def test_login_returns_bearer_token_and_current_user(client: TestClient) -> None:
    token = login(client)

    response = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["username"] == "ada"
    assert body["email"] == "ada@example.com"
    assert body["display_name"] == "Ada Lovelace"
    assert body["is_active"] is True
    assert "password" not in body
    assert "password_hash" not in body


def test_current_user_requires_valid_bearer_token(client: TestClient) -> None:
    missing_response = client.get("/api/v1/auth/me")
    assert missing_response.status_code == 401
    assert missing_response.headers["www-authenticate"] == "Bearer"

    invalid_response = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": "Bearer invalid-token"},
    )
    assert invalid_response.status_code == 401
    assert invalid_response.json()["detail"] == {
        "message": "invalid or missing bearer token"
    }


def test_login_rejects_invalid_credentials(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/token",
        json={"username": "ada", "password": "wrong-password"},
    )

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"
    assert response.json()["detail"] == {"message": "invalid username or password"}


def test_openapi_includes_auth_paths_and_bearer_security(
    client: TestClient,
) -> None:
    response = client.get("/openapi.json")

    assert response.status_code == 200
    openapi = response.json()
    assert "/api/v1/auth/token" in openapi["paths"]
    assert "/api/v1/auth/me" in openapi["paths"]
    assert "OAuth2PasswordBearer" in openapi["components"]["securitySchemes"]
    assert openapi["paths"]["/api/v1/auth/me"]["get"]["security"] == [
        {"OAuth2PasswordBearer": []}
    ]
