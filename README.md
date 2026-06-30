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
python -m pip install -e .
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

```bash
curl -X POST http://127.0.0.1:8000/api/v1/user-templates \
  -H 'Content-Type: application/json' \
  -d '{
    "name": "Welcome email",
    "template_type": "email",
    "content": "Hello {{ first_name }}",
    "variables": [{"name": "first_name", "required": true}]
  }'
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

OpenAPI documentation is available at `http://127.0.0.1:8000/docs`.

## Project Layout

```text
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
