from collections.abc import Iterator
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.user_templates.repository import InMemoryUserTemplateRepository
from app.user_templates.router import get_user_template_repository


@pytest.fixture
def client() -> Iterator[TestClient]:
    repository = InMemoryUserTemplateRepository()
    app.dependency_overrides[get_user_template_repository] = lambda: repository
    yield TestClient(app)
    app.dependency_overrides.clear()


def make_template_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "name": "Welcome email",
        "description": "A welcome message",
        "template_type": "email",
        "content": "Hello {{ first_name }}, welcome to {{ product }}!",
        "variables": [
            {
                "name": "first_name",
                "description": "Recipient first name",
                "required": True,
            },
            {
                "name": "product",
                "description": "Product name",
                "required": False,
                "default": "Torun",
            },
        ],
        "is_active": True,
    }
    payload.update(overrides)
    return payload


def create_template(client: TestClient, **overrides: object) -> dict[str, object]:
    response = client.post("/api/v1/user-templates", json=make_template_payload(**overrides))

    assert response.status_code == 201
    return response.json()


def test_user_template_crud_endpoints_return_stable_json(client: TestClient) -> None:
    created = create_template(client)
    template_id = created["id"]

    assert set(created) == {
        "id",
        "name",
        "description",
        "template_type",
        "content",
        "variables",
        "is_active",
        "created_at",
        "updated_at",
    }
    assert created["name"] == "Welcome email"
    assert created["variables"][0]["name"] == "first_name"

    list_response = client.get("/api/v1/user-templates")
    assert list_response.status_code == 200
    assert [template["id"] for template in list_response.json()] == [template_id]

    detail_response = client.get(f"/api/v1/user-templates/{template_id}")
    assert detail_response.status_code == 200
    assert detail_response.json()["id"] == template_id

    patch_response = client.patch(
        f"/api/v1/user-templates/{template_id}",
        json={"name": "Updated welcome email", "is_active": False},
    )
    assert patch_response.status_code == 200
    assert patch_response.json()["name"] == "Updated welcome email"
    assert patch_response.json()["is_active"] is False

    inactive_response = client.get("/api/v1/user-templates?include_inactive=false")
    assert inactive_response.status_code == 200
    assert inactive_response.json() == []

    delete_response = client.delete(f"/api/v1/user-templates/{template_id}")
    assert delete_response.status_code == 204
    assert delete_response.content == b""

    missing_response = client.get(f"/api/v1/user-templates/{template_id}")
    assert missing_response.status_code == 404
    assert missing_response.json()["detail"] == {
        "message": "user template not found",
        "template_id": template_id,
    }


def test_render_user_template_uses_input_and_default_variables(
    client: TestClient,
) -> None:
    created = create_template(client)

    response = client.post(
        f"/api/v1/user-templates/{created['id']}/render",
        json={"variables": {"first_name": "Ada"}},
    )

    assert response.status_code == 200
    assert response.json() == {
        "template_id": created["id"],
        "rendered_content": "Hello Ada, welcome to Torun!",
        "variables": {"first_name": "Ada", "product": "Torun"},
    }


def test_render_user_template_reports_missing_required_variables(
    client: TestClient,
) -> None:
    created = create_template(client)

    response = client.post(
        f"/api/v1/user-templates/{created['id']}/render",
        json={"variables": {}},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == {
        "message": "required template variables are missing",
        "variables": ["first_name"],
    }


def test_render_user_template_reports_unknown_content_placeholders(
    client: TestClient,
) -> None:
    created = create_template(
        client,
        content="Hello {{ first_name }} from {{ organization }}",
    )

    response = client.post(
        f"/api/v1/user-templates/{created['id']}/render",
        json={"variables": {"first_name": "Ada"}},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == {
        "message": "template content references unknown variables",
        "variables": ["organization"],
    }


def test_user_template_api_returns_validation_and_not_found_errors(
    client: TestClient,
) -> None:
    invalid_create_response = client.post(
        "/api/v1/user-templates",
        json=make_template_payload(name=" "),
    )
    assert invalid_create_response.status_code == 422

    missing_id = uuid4()
    update_response = client.patch(
        f"/api/v1/user-templates/{missing_id}",
        json={"name": "Missing"},
    )
    assert update_response.status_code == 404
    assert update_response.json()["detail"]["template_id"] == str(missing_id)

    delete_response = client.delete(f"/api/v1/user-templates/{missing_id}")
    assert delete_response.status_code == 404
    assert delete_response.json()["detail"]["template_id"] == str(missing_id)


def test_openapi_includes_user_template_request_and_response_schemas(
    client: TestClient,
) -> None:
    response = client.get("/openapi.json")

    assert response.status_code == 200
    openapi = response.json()
    assert "/api/v1/user-templates" in openapi["paths"]
    assert "/api/v1/user-templates/{template_id}/render" in openapi["paths"]
    assert "UserTemplateCreate" in openapi["components"]["schemas"]
    assert "UserTemplateUpdate" in openapi["components"]["schemas"]
    assert "UserTemplateRenderRequest" in openapi["components"]["schemas"]
    assert "UserTemplateRenderResponse" in openapi["components"]["schemas"]
