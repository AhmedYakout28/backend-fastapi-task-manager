"""FastAPI application exposing project/task CRUD with SQLite persistence."""

import logging
import time
from contextlib import asynccontextmanager, closing
from datetime import datetime

from fastapi import FastAPI, HTTPException, Request, Response, status
from starlette.middleware.base import BaseHTTPMiddleware

from app import db
from app.config import configure_logging
from app.schemas import (
    Priority,
    Status,
    ProjectCreate,
    ProjectRead,
    ProjectUpdate,
    TaskCreate,
    TaskRead,
    TaskUpdate,
)

logger = logging.getLogger("app.main")


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Log method, path, status code and latency for every request."""

    async def dispatch(self, request: Request, call_next):
        start = time.perf_counter()
        response = await call_next(request)
        latency_ms = (time.perf_counter() - start) * 1000.0
        logger.info(
            "request %s %s -> %s (%.1f ms)",
            request.method,
            request.url.path,
            response.status_code,
            latency_ms,
        )
        return response


def row_to_dict(row) -> dict:
    if isinstance(row, dict):
        return row
    return {key: row[key] for key in row.keys()}


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging()
    db.init_db()
    yield


app = FastAPI(title="factory-stress-lab", lifespan=lifespan)
app.add_middleware(RequestLoggingMiddleware)


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------


def _project_row(conn, project_id: int):
    return conn.execute(
        "SELECT * FROM projects WHERE id = ?", (project_id,)
    ).fetchone()


def _task_row(conn, task_id: int):
    return conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()


def _require_project(conn, project_id: int):
    if _project_row(conn, project_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")


# ---------------------------------------------------------------------------
# health
# ---------------------------------------------------------------------------


@app.get("/health")
def health_check():
    return {"status": "ok"}


# ---------------------------------------------------------------------------
# projects
# ---------------------------------------------------------------------------


@app.post("/projects", status_code=status.HTTP_201_CREATED)
def create_project(payload: ProjectCreate) -> ProjectRead:
    now = db.utc_now()
    with closing(db.get_connection()) as conn:
        cur = conn.execute(
            "INSERT INTO projects (name, description, created_at, updated_at) "
            "VALUES (?, ?, ?, ?)",
            (payload.name, payload.description, now, now),
        )
        conn.commit()
        row = conn.execute(
            "SELECT * FROM projects WHERE id = ?", (cur.lastrowid,)
        ).fetchone()
    logger.info("created project id=%s name=%s", row["id"], payload.name)
    return ProjectRead.model_validate(row_to_dict(row))


@app.get("/projects")
def list_projects() -> list[ProjectRead]:
    with closing(db.get_connection()) as conn:
        rows = conn.execute("SELECT * FROM projects ORDER BY id").fetchall()
    return [ProjectRead.model_validate(row_to_dict(row)) for row in rows]


@app.get("/projects/{project_id}")
def get_project(project_id: int) -> ProjectRead:
    with closing(db.get_connection()) as conn:
        row = _project_row(conn, project_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return ProjectRead.model_validate(row_to_dict(row))


@app.patch("/projects/{project_id}")
def update_project(project_id: int, payload: ProjectUpdate) -> ProjectRead:
    now = db.utc_now()
    with closing(db.get_connection()) as conn:
        row = _project_row(conn, project_id)
        if row is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
        sets = []
        params = []
        if payload.name is not None:
            sets.append("name = ?")
            params.append(payload.name)
        if payload.description is not None:
            sets.append("description = ?")
            params.append(payload.description)
        if sets:
            sets.append("updated_at = ?")
            params.append(now)
            params.append(project_id)
            conn.execute(
                "UPDATE projects SET {} WHERE id = ?".format(", ".join(sets)),
                params,
            )
            conn.commit()
            row = _project_row(conn, project_id)
    logger.info("updated project id=%s", project_id)
    return ProjectRead.model_validate(row_to_dict(row))


@app.delete("/projects/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(project_id: int) -> Response:
    with closing(db.get_connection()) as conn:
        cur = conn.execute("DELETE FROM projects WHERE id = ?", (project_id,))
        conn.commit()
        if cur.rowcount == 0:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    logger.info("deleted project id=%s", project_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------------------
# tasks
# ---------------------------------------------------------------------------


@app.post("/tasks", status_code=status.HTTP_201_CREATED)
def create_task(payload: TaskCreate) -> TaskRead:
    with closing(db.get_connection()) as conn:
        _require_project(conn, payload.project_id)
        now = db.utc_now()
        cur = conn.execute(
            "INSERT INTO tasks (project_id, title, description, priority, status, due_date, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                payload.project_id,
                payload.title,
                payload.description,
                payload.priority.value,
                payload.status.value,
                db.to_iso(payload.due_date) if payload.due_date is not None else None,
                now,
                now,
            ),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM tasks WHERE id = ?", (cur.lastrowid,)).fetchone()
    logger.info("created task id=%s project_id=%s title=%s", row["id"], payload.project_id, payload.title)
    return TaskRead.model_validate(row_to_dict(row))


@app.get("/tasks")
def list_tasks(
    project_id: int | None = None,
    status: Status | None = None,
    priority: Priority | None = None,
    due_before: datetime | None = None,
    due_after: datetime | None = None,
    overdue: bool | None = None,
) -> list[TaskRead]:
    query = "SELECT * FROM tasks"
    conditions = []
    params = []
    if project_id is not None:
        conditions.append("project_id = ?")
        params.append(project_id)
    if status is not None:
        conditions.append("status = ?")
        params.append(status.value)
    if priority is not None:
        conditions.append("priority = ?")
        params.append(priority.value)
    if due_before is not None:
        conditions.append("due_date IS NOT NULL AND due_date < ?")
        params.append(db.to_iso(due_before))
    if due_after is not None:
        conditions.append("due_date IS NOT NULL AND due_date > ?")
        params.append(db.to_iso(due_after))
    if overdue is True:
        conditions.append("due_date IS NOT NULL AND due_date < ?")
        params.append(db.utc_now())
    if conditions:
        query += " WHERE " + " AND ".join(conditions)
    query += " ORDER BY id"
    with closing(db.get_connection()) as conn:
        rows = conn.execute(query, params).fetchall()
    return [TaskRead.model_validate(row_to_dict(row)) for row in rows]


@app.get("/tasks/{task_id}")
def get_task(task_id: int) -> TaskRead:
    with closing(db.get_connection()) as conn:
        row = _task_row(conn, task_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    return TaskRead.model_validate(row_to_dict(row))


@app.patch("/tasks/{task_id}")
def update_task(task_id: int, payload: TaskUpdate) -> TaskRead:
    with closing(db.get_connection()) as conn:
        row = _task_row(conn, task_id)
        if row is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
        if payload.project_id is not None:
            _require_project(conn, payload.project_id)
        sets = []
        params = []
        if payload.project_id is not None:
            sets.append("project_id = ?")
            params.append(payload.project_id)
        if payload.title is not None:
            sets.append("title = ?")
            params.append(payload.title)
        if payload.description is not None:
            sets.append("description = ?")
            params.append(payload.description)
        if payload.priority is not None:
            sets.append("priority = ?")
            params.append(payload.priority.value)
        if payload.status is not None:
            sets.append("status = ?")
            params.append(payload.status.value)
        if payload.due_date is not None:
            sets.append("due_date = ?")
            params.append(db.to_iso(payload.due_date))
        if sets:
            sets.append("updated_at = ?")
            params.append(db.utc_now())
            params.append(task_id)
            conn.execute(
                "UPDATE tasks SET {} WHERE id = ?".format(", ".join(sets)),
                params,
            )
            conn.commit()
            row = _task_row(conn, task_id)
    logger.info("updated task id=%s", task_id)
    return TaskRead.model_validate(row_to_dict(row))


@app.delete("/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(task_id: int) -> Response:
    with closing(db.get_connection()) as conn:
        cur = conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
        conn.commit()
        if cur.rowcount == 0:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    logger.info("deleted task id=%s", task_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
