# User Template API

FastAPI service for the user template project. The current scope sets up the
application structure, configuration, route registration, a health check
endpoint, and user template CRUD/render APIs backed by an in-memory repository.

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

The delivery tests cover health check, user template CRUD, rendering from the
documented JSON examples, validation failures, not-found responses, and OpenAPI
schema availability.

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
- `examples/` contains request bodies used by both README curl examples and
  automated delivery tests.
