# factory-stress-lab

A small, production-shaped Python FastAPI task/project manager with SQLite persistence, Pydantic v2 validation, priorities/statuses, due dates and filtering, structured logging, and pytest coverage. No auth, multi-tenant users, pagination, migrations (Alembic), Docker, or frontend.

## Features

- CRUD for projects and tasks (FastAPI + stdlib sqlite3).
- Priorities: `low | medium | high | urgent`; statuses: `todo | in_progress | done`.
- Task filters: `project_id`, `status`, `priority`, `due_before`, `due_after`, `overdue`.
- Deleting a project cascades its tasks (`tasks.project_id` -> `projects(id)` ON DELETE CASCADE).
- Request logging middleware (method, path, status, latency) plus CRUD event logs.
- Config via env: `DATABASE_PATH` (default `factory-stress-lab.db`), `LOG_LEVEL` (default `INFO`), `LOG_FILE` (optional file sink).
- Consistent JSON errors: 404 `{"detail": ...}`; invalid payloads produce automatic 422.

## Setup

```powershell
cd D:\Projects\factory-stress-lab
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Run

```powershell
cd D:\Projects\factory-stress-lab
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Then open `http://127.0.0.1:8000/health` (returns `{"status": "ok"}`).

## API endpoints

| Method | Path | Success | Errors |
| --- | --- | --- | --- |
| GET | `/health` | 200 `{"status":"ok"}` | - |
| POST | `/projects` | 201 | 422 validation |
| GET | `/projects` | 200 list | - |
| GET | `/projects/{project_id}` | 200 | 404 `{"detail":...}` |
| PATCH | `/projects/{project_id}` | 200 | 404 |
| DELETE | `/projects/{project_id}` | 204 | 404 |
| POST | `/tasks` | 201 | 404 (project missing), 422 |
| GET | `/tasks` (filters) | 200 list | - |
| GET | `/tasks/{task_id}` | 200 | 404 |
| PATCH | `/tasks/{task_id}` | 200 | 404 |
| DELETE | `/tasks/{task_id}` | 204 | 404 |

Field constraints: project `name` 1..100, `description` max 500; task `project_id` >= 1, `title` 1..200, `description` max 500, `priority`/`status` enums, `due_date` optional ISO datetime.

## Example requests

PowerShell:

```powershell
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/projects -ContentType "application/json" -Body '{"name":"Alpha","description":"first project"}'
Invoke-RestMethod -Uri http://127.0.0.1:8000/tasks?status=todo -Method Get
```

curl:

```powershell
curl.exe -X POST http://127.0.0.1:8000/projects -H "Content-Type: application/json" -d '{"name":"Alpha"}'
curl.exe -X GET "http://127.0.0.1:8000/tasks?priority=high&overdue=true"
```

Task example: `{"project_id": 1, "title": "T1", "priority": "high", "status": "todo", "due_date": "2026-01-01T00:00:00Z"}`.

## Filtering examples

`GET /tasks` supports `project_id=1`, `status=todo`, `priority=high`, `due_before=2026-06-01T00:00:00Z`, `due_after=2019-01-01T00:00:00Z`, and `overdue=true` (tasks with a due date in the past). Filters combine with AND.

## Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

## Layout

```
factory-stress-lab/
  requirements.txt
  pytest.ini
  app/            # __init__.py, config.py, db.py, schemas.py, main.py
  tests/          # conftest.py, test_api.py
  .venv/
```

## Limitations

- No auth, multi-tenant users, pagination, Alembic migrations, Docker, or frontend.
- Duplicate project name raises an unhandled `sqlite3.IntegrityError` -> 500 (not mapped).
- `TaskUpdate` cannot clear `due_date` back to `null` (only sets it when not None).
- `opencode` CLI is not on PATH; telemetry is recorded from session evidence only.

## Author
**Ahmed Yakout**
