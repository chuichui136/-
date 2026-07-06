from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.auth.dependencies import get_user_repository
from app.auth.repository import InMemoryUserRepository
from app.auth.schemas import UserCreate
from app.main import app
from app.rbac.dependencies import get_rbac_repository
from app.rbac.repository import InMemoryRBACRepository


@pytest.fixture
def rbac_context() -> Iterator[tuple[TestClient, InMemoryUserRepository]]:
    user_repository = InMemoryUserRepository(
        initial_users=[
            UserCreate(
                username="admin",
                email="admin@example.com",
                display_name="Admin User",
                password="admin-password",
            ),
            UserCreate(
                username="viewer",
                email="viewer@example.com",
                display_name="Viewer User",
                password="viewer-password",
            ),
        ]
    )
    rbac_repository = InMemoryRBACRepository()
    admin_user = user_repository.get_by_username("admin")
    admin_role = rbac_repository.get_role_by_name("admin")
    rbac_repository.assign_role(admin_user.id, admin_role.id)

    app.dependency_overrides[get_user_repository] = lambda: user_repository
    app.dependency_overrides[get_rbac_repository] = lambda: rbac_repository
    yield TestClient(app), user_repository
    app.dependency_overrides.clear()


def login(client: TestClient, username: str, password: str) -> str:
    response = client.post(
        "/api/v1/auth/token",
        json={"username": username, "password": password},
    )
    assert response.status_code == 200
    return str(response.json()["access_token"])


def auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_rbac_endpoints_require_authentication_and_permissions(
    rbac_context: tuple[TestClient, InMemoryUserRepository],
) -> None:
    client, _ = rbac_context

    missing_response = client.get("/api/v1/rbac/roles")
    assert missing_response.status_code == 401

    viewer_token = login(client, "viewer", "viewer-password")
    forbidden_response = client.get(
        "/api/v1/rbac/roles",
        headers=auth_headers(viewer_token),
    )
    assert forbidden_response.status_code == 403
    assert forbidden_response.json()["detail"] == {
        "message": "permission denied",
        "permission": "roles:manage",
    }


def test_role_management_and_user_role_assignment_flow(
    rbac_context: tuple[TestClient, InMemoryUserRepository],
) -> None:
    client, user_repository = rbac_context
    admin_token = login(client, "admin", "admin-password")
    headers = auth_headers(admin_token)
    viewer_user = user_repository.get_by_username("viewer")

    permissions_response = client.get("/api/v1/rbac/permissions", headers=headers)
    assert permissions_response.status_code == 200
    assert "roles:manage" in {
        permission["code"] for permission in permissions_response.json()
    }

    reader_response = client.post(
        "/api/v1/rbac/roles",
        headers=headers,
        json={
            "name": "reader",
            "description": "Read templates",
            "permission_codes": ["user_templates:read"],
        },
    )
    assert reader_response.status_code == 201
    reader_role = reader_response.json()

    renderer_response = client.post(
        "/api/v1/rbac/roles",
        headers=headers,
        json={
            "name": "renderer",
            "permission_codes": ["user_templates:render"],
        },
    )
    assert renderer_response.status_code == 201
    renderer_role = renderer_response.json()

    for role in (reader_role, renderer_role):
        grant_response = client.post(
            f"/api/v1/rbac/users/{viewer_user.id}/roles/{role['id']}",
            headers=headers,
        )
        assert grant_response.status_code == 201
        assert grant_response.json() == {
            "user_id": str(viewer_user.id),
            "role_id": role["id"],
        }

    user_roles_response = client.get(
        f"/api/v1/rbac/users/{viewer_user.id}/roles",
        headers=headers,
    )
    assert user_roles_response.status_code == 200
    assert user_roles_response.json()["permissions"] == [
        "user_templates:read",
        "user_templates:render",
    ]

    update_response = client.put(
        f"/api/v1/rbac/roles/{reader_role['id']}/permissions",
        headers=headers,
        json={"permission_codes": ["user_templates:update"]},
    )
    assert update_response.status_code == 200
    assert update_response.json()["permission_codes"] == ["user_templates:update"]

    delete_response = client.delete(
        f"/api/v1/rbac/roles/{reader_role['id']}",
        headers=headers,
    )
    assert delete_response.status_code == 204

    after_delete_response = client.get(
        f"/api/v1/rbac/users/{viewer_user.id}/roles",
        headers=headers,
    )
    assert after_delete_response.status_code == 200
    assert after_delete_response.json()["permissions"] == ["user_templates:render"]


def test_rbac_api_returns_stable_error_shapes(
    rbac_context: tuple[TestClient, InMemoryUserRepository],
) -> None:
    client, user_repository = rbac_context
    admin_token = login(client, "admin", "admin-password")
    headers = auth_headers(admin_token)
    admin_user = user_repository.get_by_username("admin")

    duplicate_response = client.post(
        "/api/v1/rbac/roles",
        headers=headers,
        json={"name": "admin", "permission_codes": []},
    )
    assert duplicate_response.status_code == 409
    assert duplicate_response.json()["detail"] == {
        "message": "role already exists",
        "name": "admin",
    }

    invalid_permission_response = client.post(
        "/api/v1/rbac/roles",
        headers=headers,
        json={"name": "invalid_permissions", "permission_codes": ["missing:read"]},
    )
    assert invalid_permission_response.status_code == 400
    assert invalid_permission_response.json()["detail"] == {
        "message": "permission not found",
        "permission": "missing:read",
    }

    missing_role_response = client.delete(
        f"/api/v1/rbac/users/{admin_user.id}/roles/00000000-0000-0000-0000-000000000000",
        headers=headers,
    )
    assert missing_role_response.status_code == 404
    assert missing_role_response.json()["detail"] == {
        "message": "role not found",
        "role_id": "00000000-0000-0000-0000-000000000000",
    }


def test_openapi_includes_rbac_paths_and_schemas(
    rbac_context: tuple[TestClient, InMemoryUserRepository],
) -> None:
    client, _ = rbac_context

    response = client.get("/openapi.json")

    assert response.status_code == 200
    openapi = response.json()
    assert "/api/v1/rbac/roles" in openapi["paths"]
    assert "/api/v1/rbac/users/{user_id}/roles/{role_id}" in openapi["paths"]
    assert "RoleCreate" in openapi["components"]["schemas"]
    assert "RolePermissionsUpdate" in openapi["components"]["schemas"]
    assert "UserRolesResponse" in openapi["components"]["schemas"]
    assert openapi["paths"]["/api/v1/rbac/roles"]["get"]["security"] == [
        {"OAuth2PasswordBearer": []}
    ]
