# User Template API

FastAPI service scaffold for the user template project. The current scope sets
up the application structure, configuration, route registration, and a health
check endpoint so later records can add the user template domain model,
storage, and REST APIs.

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
    router.py
  main.py
```

- `app.main` builds the FastAPI application.
- `app.core.config` loads application settings from environment variables.
- `app.api.router` registers versioned API routes.
- `app.user_templates` is reserved for the upcoming user template module.
