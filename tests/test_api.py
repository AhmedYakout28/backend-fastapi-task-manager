import logging

from app.config import configure_logging


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_create_project(client):
    response = client.post("/projects", json={"name": "Alpha", "description": "first project"})
    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Alpha"
    assert body["description"] == "first project"
    assert isinstance(body["id"], int)
    assert "created_at" in body
    assert "updated_at" in body


def test_create_project_empty_name(client):
    assert client.post("/projects", json={"name": ""}).status_code == 422
    assert client.post("/projects", json={"name": "   "}).status_code == 422


def test_list_projects(client):
    client.post("/projects", json={"name": "Alpha"})
    client.post("/projects", json={"name": "Beta"})
    response = client.get("/projects")
    assert response.status_code == 200
    assert len(response.json()) == 2


def test_get_project(client):
    project_id = client.post("/projects", json={"name": "Alpha"}).json()["id"]
    response = client.get("/projects/{}".format(project_id))
    assert response.status_code == 200
    assert response.json()["id"] == project_id


def test_get_project_404(client):
    response = client.get("/projects/999")
    assert response.status_code == 404
    assert "detail" in response.json()


def test_update_project(client):
    project_id = client.post("/projects", json={"name": "Alpha"}).json()["id"]
    response = client.patch(
        "/projects/{}".format(project_id),
        json={"name": "Alpha2", "description": "updated"},
    )
    assert response.status_code == 200
    assert response.json()["name"] == "Alpha2"
    assert response.json()["description"] == "updated"


def test_delete_project_cascades_tasks(client):
    project_id = client.post("/projects", json={"name": "Alpha"}).json()["id"]
    client.post(
        "/tasks",
        json={"project_id": project_id, "title": "T1", "priority": "high", "status": "todo"},
    )
    response = client.delete("/projects/{}".format(project_id))
    assert response.status_code == 204
    assert client.get("/tasks").json() == []


def test_task_crud(client):
    project_id = client.post("/projects", json={"name": "P"}).json()["id"]
    create = client.post(
        "/tasks",
        json={
            "project_id": project_id,
            "title": "T1",
            "priority": "high",
            "status": "todo",
            "due_date": "2026-01-01T00:00:00Z",
        },
    )
    assert create.status_code == 201
    task = create.json()
    task_id = task["id"]
    assert task["title"] == "T1"
    assert task["priority"] == "high"
    assert task["due_date"].startswith("2026-01-01")
    get = client.get("/tasks/{}".format(task_id))
    assert get.status_code == 200
    assert get.json()["id"] == task_id
    patch = client.patch("/tasks/{}".format(task_id), json={"title": "T1b", "status": "done"})
    assert patch.status_code == 200
    assert patch.json()["title"] == "T1b"
    assert patch.json()["status"] == "done"
    delete = client.delete("/tasks/{}".format(task_id))
    assert delete.status_code == 204
    assert client.get("/tasks/{}".format(task_id)).status_code == 404


def test_create_task_missing_project(client):
    response = client.post(
        "/tasks",
        json={"project_id": 999, "title": "T", "priority": "low", "status": "todo"},
    )
    assert response.status_code == 404
    assert "detail" in response.json()


def test_task_not_found(client):
    assert client.get("/tasks/999").status_code == 404
    response = client.patch("/tasks/999", json={"title": "x"})
    assert response.status_code == 404
    response = client.delete("/tasks/999")
    assert response.status_code == 404


def test_task_validation_errors(client):
    project_id = client.post("/projects", json={"name": "P"}).json()["id"]
    payload = {"project_id": project_id, "title": "T", "priority": "high", "status": "todo"}
    assert client.post("/tasks", json={**payload, "title": ""}).status_code == 422
    assert client.post("/tasks", json={**payload, "priority": "urgent!"}).status_code == 422
    assert client.post("/tasks", json={**payload, "status": "finished"}).status_code == 422
    assert client.post("/tasks", json={**payload, "due_date": "not-a-date"}).status_code == 422


def test_task_filters(client):
    p1 = client.post("/projects", json={"name": "P1"}).json()["id"]
    p2 = client.post("/projects", json={"name": "P2"}).json()["id"]
    base = {"project_id": p1, "title": "T", "priority": "medium", "status": "todo"}
    client.post("/tasks", json={**base, "title": "A", "priority": "high", "due_date": "2020-01-01T00:00:00Z"})
    client.post("/tasks", json={**base, "title": "B", "priority": "low", "status": "done"})
    client.post(
        "/tasks",
        json={"project_id": p2, "title": "C", "priority": "urgent", "status": "in_progress", "due_date": "2030-01-01T00:00:00Z"},
    )
    client.post("/tasks", json={**base, "title": "D"})

    def titles(params):
        response = client.get("/tasks", params=params)
        assert response.status_code == 200
        return sorted(task["title"] for task in response.json())

    assert titles({"project_id": p1}) == ["A", "B", "D"]
    assert titles({"status": "todo"}) == ["A", "D"]
    assert titles({"priority": "high"}) == ["A"]
    assert titles({"due_before": "2026-06-01T00:00:00Z"}) == ["A"]
    assert titles({"due_after": "2019-01-01T00:00:00Z"}) == ["A", "C"]
    assert titles({"overdue": True}) == ["A"]


def test_request_logging(caplog, client):
    with caplog.at_level(logging.INFO):
        client.get("/health")
    messages = [record.getMessage() for record in caplog.records]
    assert any("GET /health" in message for message in messages)


def test_crud_logging(caplog, client):
    with caplog.at_level(logging.INFO):
        client.post("/projects", json={"name": "Alpha"})
    assert any("created project" in record.getMessage() for record in caplog.records)


def test_log_file_sink(tmp_path, monkeypatch):
    log_file = tmp_path / "app.log"
    monkeypatch.setenv("LOG_FILE", str(log_file))
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.db"))
    from fastapi.testclient import TestClient

    from app.main import app

    configure_logging()
    with TestClient(app) as test_client:
        response = test_client.get("/health")
        assert response.status_code == 200
    assert log_file.exists()
    content = log_file.read_text()
    assert "/health" in content
