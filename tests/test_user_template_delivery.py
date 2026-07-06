import json
from collections.abc import Iterator
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.auth.security import token_for_username
from app.main import app
from app.user_templates.repository import InMemoryUserTemplateRepository
from app.user_templates.router import get_user_template_repository

EXAMPLES_DIR = Path(__file__).resolve().parents[1] / "examples"


def load_example(name: str) -> dict[str, object]:
    return json.loads((EXAMPLES_DIR / name).read_text(encoding="utf-8"))


def assert_error_detail(
    response_json: dict[str, object],
    *,
    message: str,
) -> None:
    detail = response_json["detail"]
    assert isinstance(detail, dict)
    assert detail["message"] == message


def assert_validation_error(response_json: dict[str, object], field_name: str) -> None:
    detail = response_json["detail"]
    assert isinstance(detail, list)
    assert any(field_name in error["loc"] for error in detail)


def auth_headers(username: str = "admin") -> dict[str, str]:
    return {"Authorization": f"Bearer {token_for_username(username)}"}


def create_example_template(client: TestClient) -> dict[str, object]:
    response = client.post(
        "/api/v1/user-templates",
        headers=auth_headers(),
        json=load_example("user_template_welcome_email.json"),
    )

    assert response.status_code == 201
    return response.json()


def render_example_template(
    client: TestClient,
    template_id: str,
) -> dict[str, object]:
    response = client.post(
        f"/api/v1/user-templates/{template_id}/render",
        headers=auth_headers(),
        json=load_example("render_welcome_email.json"),
    )

    assert response.status_code == 200
    return response.json()


def assert_template_shape(template: dict[str, object]) -> None:
    assert set(template) == {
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
    assert isinstance(template["id"], str)
    assert isinstance(template["variables"], list)


def assert_render_shape(rendered: dict[str, object], template_id: str) -> None:
    assert set(rendered) == {"template_id", "rendered_content", "variables"}
    assert rendered["template_id"] == template_id
    assert rendered["rendered_content"] == (
        "Hello Ada, welcome to Torun. Your role is admin."
    )
    assert rendered["variables"] == {
        "first_name": "Ada",
        "product": "Torun",
        "role": "admin",
    }


def test_health_check_supports_delivery_validation() -> None:
    with TestClient(app) as client:
        response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "User Template API",
        "version": "0.1.0",
        "environment": "local",
    }


def test_documented_examples_create_and_render_a_template(
    client: TestClient,
) -> None:
    created = create_example_template(client)
    assert_template_shape(created)
    assert created["name"] == "Welcome email"

    rendered = render_example_template(client, str(created["id"]))
    assert_render_shape(rendered, str(created["id"]))


def test_template_crud_flow_covers_list_detail_update_and_delete(
    client: TestClient,
) -> None:
    created = create_example_template(client)
    template_id = str(created["id"])

    list_response = client.get("/api/v1/user-templates", headers=auth_headers())
    assert list_response.status_code == 200
    assert [template["id"] for template in list_response.json()] == [template_id]

    detail_response = client.get(
        f"/api/v1/user-templates/{template_id}",
        headers=auth_headers(),
    )
    assert detail_response.status_code == 200
    assert detail_response.json()["id"] == template_id

    update_response = client.patch(
        f"/api/v1/user-templates/{template_id}",
        headers=auth_headers(),
        json={
            "name": "Updated welcome email",
            "content": "Hi {{ first_name }} from {{ product }}",
            "is_active": False,
        },
    )
    assert update_response.status_code == 200
    assert update_response.json()["name"] == "Updated welcome email"
    assert update_response.json()["is_active"] is False

    active_only_response = client.get(
        "/api/v1/user-templates?include_inactive=false",
        headers=auth_headers(),
    )
    assert active_only_response.status_code == 200
    assert active_only_response.json() == []

    delete_response = client.delete(
        f"/api/v1/user-templates/{template_id}",
        headers=auth_headers(),
    )
    assert delete_response.status_code == 204
    assert delete_response.content == b""

    missing_response = client.get(
        f"/api/v1/user-templates/{template_id}",
        headers=auth_headers(),
    )
    assert missing_response.status_code == 404
    assert_error_detail(missing_response.json(), message="user template not found")


def test_template_create_update_and_render_validation_failures(
    client: TestClient,
) -> None:
    invalid_create_response = client.post(
        "/api/v1/user-templates",
        headers=auth_headers(),
        json={
            **load_example("user_template_welcome_email.json"),
            "name": " ",
        },
    )
    assert invalid_create_response.status_code == 422
    assert_validation_error(invalid_create_response.json(), "name")

    duplicate_variables_response = client.patch(
        f"/api/v1/user-templates/{create_example_template(client)['id']}",
        headers=auth_headers(),
        json={
            "variables": [
                {"name": "first_name", "required": True},
                {"name": "first_name", "required": False},
            ]
        },
    )
    assert duplicate_variables_response.status_code == 422
    assert_validation_error(duplicate_variables_response.json(), "variables")

    missing_required_template = create_example_template(
        client,
    )
    missing_required_response = client.post(
        f"/api/v1/user-templates/{missing_required_template['id']}/render",
        headers=auth_headers(),
        json={"variables": {}},
    )
    assert missing_required_response.status_code == 400
    assert_error_detail(
        missing_required_response.json(),
        message="required template variables are missing",
    )

    unknown_placeholder_template_response = client.post(
        "/api/v1/user-templates",
        headers=auth_headers(),
        json={
            **load_example("user_template_welcome_email.json"),
            "content": "Hello {{ first_name }} from {{ organization }}",
        },
    )
    assert unknown_placeholder_template_response.status_code == 201
    unknown_placeholder_response = client.post(
        f"/api/v1/user-templates/{unknown_placeholder_template_response.json()['id']}/render",
        headers=auth_headers(),
        json=load_example("render_welcome_email.json"),
    )
    assert unknown_placeholder_response.status_code == 400
    assert_error_detail(
        unknown_placeholder_response.json(),
        message="template content references unknown variables",
    )


def test_missing_template_operations_return_404(client: TestClient) -> None:
    missing_id = str(uuid4())

    for method, path, kwargs in [
        (
            "get",
            f"/api/v1/user-templates/{missing_id}",
            {"headers": auth_headers()},
        ),
        (
            "patch",
            f"/api/v1/user-templates/{missing_id}",
            {"headers": auth_headers(), "json": {"name": "Missing"}},
        ),
        (
            "delete",
            f"/api/v1/user-templates/{missing_id}",
            {"headers": auth_headers()},
        ),
        (
            "post",
            f"/api/v1/user-templates/{missing_id}/render",
            {
                "headers": auth_headers(),
                "json": load_example("render_welcome_email.json"),
            },
        ),
    ]:
        response = getattr(client, method)(path, **kwargs)
        assert response.status_code == 404
        assert response.json()["detail"] == {
            "message": "user template not found",
            "template_id": missing_id,
        }


def test_openapi_schema_is_available_for_delivery_review(client: TestClient) -> None:
    response = client.get("/openapi.json")

    assert response.status_code == 200
    openapi = response.json()
    assert "/api/v1/health" in openapi["paths"]
    assert "/api/v1/user-templates" in openapi["paths"]
    assert "/api/v1/user-templates/{template_id}" in openapi["paths"]
    assert "/api/v1/user-templates/{template_id}/render" in openapi["paths"]
    assert "UserTemplateCreate" in openapi["components"]["schemas"]
    assert "UserTemplateRenderRequest" in openapi["components"]["schemas"]


@pytest.fixture
def client() -> Iterator[TestClient]:
    repository = InMemoryUserTemplateRepository()
    app.dependency_overrides[get_user_template_repository] = lambda: repository
    yield TestClient(app)
    app.dependency_overrides.clear()
