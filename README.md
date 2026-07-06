# User Template API

FastAPI service for the user template project. The current scope sets up the
application structure, configuration, route registration, a health check
endpoint, and user template CRUD/render APIs backed by an in-memory repository.
It also includes a minimal authentication foundation with in-memory users,
secure password hashing, bearer access tokens, a current-user dependency, and
RBAC role/permission management.

## Requirements

- Python 3.11+

## Setup

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e '.[dev]'
```

## Run

```bash
uvicorn app.main:app --reload
```

The service starts at `http://127.0.0.1:8000`.

## Health Check

```bash
curl http://127.0.0.1:8000/api/v1/health
```

Expected response:

```json
{
  "status": "ok",
  "service": "User Template API",
  "version": "0.1.0",
  "environment": "local"
}
```

## Authentication

The API is mounted under `/api/v1/auth`.

For local development, the in-memory user repository starts with one demo user:

```text
username: demo
password: demo-password
```

Create a bearer access token:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/auth/token \
  -H 'Content-Type: application/json' \
  -d '{"username": "demo", "password": "demo-password"}'
```

Expected response shape:

```json
{
  "access_token": "<jwt>",
  "token_type": "bearer"
}
```

Use the token to fetch the current user:

```bash
curl http://127.0.0.1:8000/api/v1/auth/me \
  -H "Authorization: Bearer $ACCESS_TOKEN"
```

Expected response shape:

```json
{
  "id": "d8b68d1c-e499-4ec3-a300-fd7acfc67232",
  "username": "demo",
  "email": "demo@example.com",
  "display_name": "Demo User",
  "is_active": true,
  "created_at": "2026-07-06T07:00:00Z",
  "updated_at": "2026-07-06T07:00:00Z"
}
```

Password hashes are stored only inside the user repository and are never returned
by API responses. `GET /api/v1/auth/me` uses the shared `get_current_user`
dependency and returns `401` when the bearer token is missing or invalid.

## RBAC

The RBAC API is mounted under `/api/v1/rbac` and uses bearer authentication.
The default `demo` user is assigned the preset `admin` role at startup.

Preset permissions:

- `user_templates:create`
- `user_templates:read`
- `user_templates:update`
- `user_templates:delete`
- `user_templates:render`
- `roles:manage`
- `users:manage`

Preset roles:

- `admin` has every permission.
- `template_manager` can create, read, update, delete, and render templates.
- `template_viewer` can read and render templates.

Management endpoints:

- `GET /api/v1/rbac/permissions` lists permissions.
- `POST /api/v1/rbac/roles` creates a role.
- `GET /api/v1/rbac/roles` lists roles.
- `GET /api/v1/rbac/roles/{id}` returns one role.
- `PATCH /api/v1/rbac/roles/{id}` updates role metadata or permissions.
- `DELETE /api/v1/rbac/roles/{id}` deletes a role and removes user
  assignments for that role.
- `PUT /api/v1/rbac/roles/{id}/permissions` replaces a role's permissions.
- `GET /api/v1/rbac/users/{user_id}/roles` returns assigned roles and merged
  effective permissions.
- `POST /api/v1/rbac/users/{user_id}/roles/{role_id}` grants a role.
- `DELETE /api/v1/rbac/users/{user_id}/roles/{role_id}` removes a role.

Use `app.rbac.dependencies.require_permission("resource:action")` to protect
future endpoints. Missing or invalid bearer tokens still return `401`; an
authenticated user without the required permission receives a stable `403`
response with `message=permission denied`.

## User Templates

The API is mounted under `/api/v1/user-templates`.

Create a typical email template:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/user-templates \
  -H 'Content-Type: application/json' \
  --data-binary @examples/user_template_welcome_email.json
```

Render the template with request variables. Replace `$TEMPLATE_ID` with the
`id` returned by the create request:

```bash
curl -X POST "http://127.0.0.1:8000/api/v1/user-templates/$TEMPLATE_ID/render" \
  -H 'Content-Type: application/json' \
  --data-binary @examples/render_welcome_email.json
```

Expected rendered response shape:

```json
{
  "template_id": "d8b68d1c-e499-4ec3-a300-fd7acfc67232",
  "rendered_content": "Hello Ada, welcome to Torun. Your role is admin.",
  "variables": {
    "first_name": "Ada",
    "product": "Torun",
    "role": "admin"
  }
}
```

Update a template:

```bash
curl -X PATCH "http://127.0.0.1:8000/api/v1/user-templates/$TEMPLATE_ID" \
  -H 'Content-Type: application/json' \
  -d '{"name": "Updated welcome email", "is_active": false}'
```

Delete a template:

```bash
curl -X DELETE "http://127.0.0.1:8000/api/v1/user-templates/$TEMPLATE_ID"
```

Available operations:

- `POST /api/v1/user-templates` creates a template.
- `GET /api/v1/user-templates` lists templates. Pass
  `include_inactive=false` to hide inactive templates.
- `GET /api/v1/user-templates/{id}` returns one template.
- `PATCH /api/v1/user-templates/{id}` updates a template.
- `DELETE /api/v1/user-templates/{id}` deletes a template.
- `POST /api/v1/user-templates/{id}/render` renders `{{ variable }}`
  placeholders with request variables and configured defaults.

Validation behavior:

- Missing or malformed request fields return `422`.
- Missing template ids return `404` with `message=user template not found`.
- Missing required render variables return `400`.
- Content placeholders not declared in `variables` return `400`.

OpenAPI documentation is available at `http://127.0.0.1:8000/docs`.

## Tests

Run the automated checks from the repository root:

```bash
python -m pytest
python -m ruff check .
```

The delivery tests cover health check, authentication, RBAC role and user-role
management, user template CRUD, rendering from the documented JSON examples,
validation failures, not-found responses, and OpenAPI schema availability.

## Project Layout

```text
examples/
  render_welcome_email.json
  user_template_welcome_email.json
app/
  api/
    routes/
      health.py
    router.py
  core/
    config.py
  auth/
    dependencies.py
    repository.py
    router.py
    schemas.py
    security.py
  rbac/
    dependencies.py
    repository.py
    router.py
    schemas.py
  user_templates/
    repository.py
    router.py
    schemas.py
  main.py
```

- `app.main` builds the FastAPI application.
- `app.core.config` loads application settings from environment variables.
- `app.api.router` registers versioned API routes.
- `app.user_templates.schemas` defines Pydantic domain schemas and validation.
- `app.user_templates.repository` exposes a repository interface plus an
  in-memory implementation that can be replaced by a database-backed adapter.
- `app.user_templates.router` exposes CRUD and render endpoints.
- `app.auth.schemas` defines public user, login, and token schemas.
- `app.auth.repository` exposes a user repository interface plus an in-memory
  implementation that hashes passwords and returns public user models.
- `app.auth.security` implements PBKDF2 password hashing and HS256 bearer token
  creation/validation using the Python standard library.
- `app.auth.dependencies` exposes `get_current_user` for protected endpoints.
- `app.auth.router` exposes login and current-user endpoints.
- `app.rbac.schemas` defines permission, role, and user-role response schemas.
- `app.rbac.repository` exposes an RBAC repository interface plus an in-memory
  implementation with preset roles and assignment cleanup.
- `app.rbac.dependencies` exposes `require_permission` for authorization.
- `app.rbac.router` exposes role and user-role management endpoints.
- `examples/` contains request bodies used by both README curl examples and
  automated delivery tests.
