import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlmodel import Session, select

from app.database.db import get_session, make_engine
from app.database.models import Task
from app.auth import set_password
from app.main import create_app
from seed import seed_demo

PASSWORD = "local-test-account-123"


@pytest.fixture
def database(tmp_path):
    engine = make_engine(tmp_path / "test.db")
    yield engine
    engine.dispose()


@pytest.fixture
def client(database):
    app = create_app(database)
    with TestClient(app) as test_client:
        with Session(database) as session:
            set_password(session, 1, "student-one", PASSWORD)
        response = test_client.post("/auth/login", json={"username": "student-one", "password": PASSWORD})
        assert response.status_code == 200
        test_client.headers["Authorization"] = f"Bearer {response.json()['access_token']}"
        yield test_client


@pytest.fixture
def payload(client):
    return {
        "title": "Сдать отчёт по базам данных",
        "student_id": client.get("/students").json()[0]["id"],
        "subject_id": client.get("/subjects").json()[0]["id"],
        "due_date": "2026-12-01",
        "priority": "Высокий",
    }


def test_password_change_revokes_existing_session(client):
    new_password = "changed-test-password-123"
    assert client.put("/auth/password", json={
        "current_password": PASSWORD, "new_password": new_password,
    }).status_code == 204
    assert client.get("/tasks").status_code == 401
    login = {"username": "student-one", "password": PASSWORD}
    assert client.post("/auth/login", json=login).status_code == 401
    login["password"] = new_password
    assert client.post("/auth/login", json=login).status_code == 200


def test_get_list(client):
    response = client.get("/tasks")
    assert response.status_code == 200
    assert isinstance(response.json(), list)
    assert len(response.json()) == 3
    assert {task["student_id"] for task in response.json()} == {1}


def test_task_order_and_validation(client):
    def get_sorted(**params):
        response = client.get("/tasks", params=params)
        assert response.status_code == 200
        return response.json()

    assert [row["priority"] for row in get_sorted(sort="priority", descending=True)] == [
        "Высокий", "Средний", "Низкий",
    ]
    titles = [row["title"] for row in get_sorted(sort="title")]
    assert titles == sorted(titles, key=str.casefold)
    assert [row["title"] for row in get_sorted(sort="title", descending=True)] == titles[::-1]
    assert len(get_sorted(sort="title", search="интегралы")) == 1
    assert client.get("/tasks", params={"sort": "unknown"}).status_code == 422


def test_new_subject_and_recommendation(client, payload):
    result = client.post("/subjects", json={"name": " Физика "})
    assert result.status_code == 201
    subject = result.json()
    assert subject["name"] == "Физика"
    assert subject in client.get("/subjects").json()
    assert client.post("/subjects", json={"name": "физика"}).status_code == 409
    for task in client.get("/tasks").json():
        client.patch(f"/tasks/{task['id']}", json={"status": "Выполнена"})
    assert client.get("/recommendation").json() is None
    task = client.post("/tasks", json={**payload, "subject_id": subject["id"]}).json()
    assert client.get("/recommendation").json()["id"] == task["id"]


def test_create_and_read(client, payload):
    response = client.post("/tasks", json=payload)
    assert response.status_code == 201
    task = response.json()
    assert isinstance(task["id"], int)
    assert task["status"] == "К выполнению"
    assert all(task[key] == value for key, value in payload.items())
    assert client.get(f"/tasks/{task['id']}").json() == task


def test_patch_persists_only_requested_fields(client, payload):
    old = client.post("/tasks", json=payload).json()
    url = f"/tasks/{old['id']}"
    change = {"due_date": "2026-12-08"}
    assert client.patch(url, json=change).status_code == 200
    assert client.get(url).json() == old | change
    assert client.patch(url, json={"status": "Выполнена"}).json()["status"] == "Выполнена"


def test_combined_filters(client, payload):
    original = client.post("/tasks", json=payload).json()
    # Каждый сосед отличается ровно по одному критерию.
    for difference in [
        {"subject_id": 2}, {"status": "В работе"},
        {"due_date": "2026-11-30"}, {"due_date": "2026-12-02"}, {"title": "Сдать проект"},
    ]:
        assert client.post("/tasks", json=payload | difference).status_code == 201
    params = dict(student_id=1, subject_id=1, status="К выполнению",
                  due_from="2026-12-01", due_to="2026-12-01", search="ОТЧЁТ")
    assert client.get("/tasks", params=params).json() == [original]
    assert client.get("/tasks", params={"search": "%"}).json() == []
    assert client.get("/tasks", params={"due_from": "2026-12-02", "due_to": "2026-12-01"}).status_code == 422


def test_delete_then_404(client, payload, database):
    task_id = client.post("/tasks", json=payload).json()["id"]
    url = f"/tasks/{task_id}"
    assert client.delete(url).status_code == 204
    assert client.get(url).status_code == 404
    assert client.patch(url, json={"priority": "Низкий"}).status_code == 404
    assert client.delete(url).status_code == 404
    with Session(database) as session:
        assert session.get(Task, task_id) is None


@pytest.mark.parametrize("invalid", [
    {"title": "  "}, {"status": "готово"}, {"priority": "!"}, {"subject_id": 999},
    {"due_date": "завтра"}, {"id": 5},
])
def test_create_invalid(client, payload, invalid):
    assert client.post("/tasks", json=payload | invalid).status_code == 422


def test_required_fields(client):
    assert client.post("/tasks", json={}).status_code == 422


@pytest.mark.parametrize("invalid", [{"due_date": None}, {"title": " "}, {"subject_id": 999}])
def test_bad_patch_keeps_original(client, invalid):
    before = client.get("/tasks/1").json()
    assert client.patch("/tasks/1", json=invalid).status_code == 422
    assert client.get("/tasks/1").json() == before


def test_seed_preserves_user_changes(client, database):
    client.patch("/tasks/1", json={"title": "Моё название"})
    client.delete("/tasks/2")
    assert seed_demo(database) is False
    assert client.get("/tasks/1").json()["title"] == "Моё название"
    assert client.get("/tasks/2").status_code == 404
    with Session(database) as session:
        assert len(session.exec(select(Task)).all()) == 4


def test_owner_authorization(client, payload, database):
    with Session(database) as session:
        set_password(session, 2, "student-two", PASSWORD)
    task_id = next(task.id for task in _tasks_of(database, 2))
    target = f"/tasks/{task_id}"
    for method, args in [("GET", {}), ("PATCH", {"json": {"title": "Проверка"}}), ("DELETE", {})]:
        assert client.request(method, target, **args).status_code == 404
    assert client.get("/tasks", params={"student_id": 2}).status_code == 403
    assert client.post("/tasks", json=payload | {"student_id": 2}).status_code == 403
    mine = client.post("/tasks", json=payload).json()
    assert client.patch(f"/tasks/{mine['id']}", json={"student_id": 2}).status_code == 403
    response = client.post("/auth/login", json={"username": "student-two", "password": PASSWORD})
    assert response.status_code == 200
    headers = {"Authorization": f"Bearer {response.json()['access_token']}"}
    assert client.get(target, headers=headers).status_code == 200
    assert client.get(f"/tasks/{mine['id']}", headers=headers).status_code == 404


def _tasks_of(database, student_id):
    with Session(database) as session:
        return session.exec(select(Task).where(Task.student_id == student_id)).all()


def test_missing_wrong_and_expired_credentials(client, monkeypatch):
    assert client.get("/tasks", headers={"Authorization": ""}).status_code == 401
    assert client.get("/tasks", headers={"Authorization": "Bearer invalid"}).status_code == 401
    assert client.post("/auth/login", json={"username": "student-one", "password": "wrong"}).status_code == 401
    from app import auth

    future = auth.time.time() + auth.SESSION_SECONDS + 1
    monkeypatch.setattr(auth.time, "time", lambda: future)
    assert client.get("/tasks").status_code == 401


def test_secrets_stay_out_of_errors_and_sql_logs(client, database, caplog):
    # Уникальный маркер проверяет отражение тела запроса и параметры SQL.
    database.echo = True
    secret = "private-local-marker-" * 10
    response = client.post("/auth/login", json={"username": "student-one", "password": secret})
    assert response.status_code == 422
    assert secret not in response.text
    response = client.post("/auth/login", json={"username": secret[:45], "password": secret[:45]})
    assert response.status_code == 401
    assert secret[:45] not in response.text + caplog.text


def test_rollback_after_flush(database):
    app = create_app(database)
    flushed = []

    def abort_commit(session):
        session.flush()
        flushed.append(True)
        raise RuntimeError("Тестовый сбой после записи в транзакцию")

    def failing_session():
        with Session(database) as session:
            event.listen(session, "before_commit", abort_commit)
            yield session

    with TestClient(app, raise_server_exceptions=False) as client:
        with Session(database) as session:
            set_password(session, 1, "student-one", PASSWORD)
        login = client.post("/auth/login", json={"username": "student-one", "password": PASSWORD})
        client.headers["Authorization"] = f"Bearer {login.json()['access_token']}"
        before = client.get("/tasks/1").json()
        app.dependency_overrides[get_session] = failing_session
        assert client.patch("/tasks/1", json={"title": "Проверка отката"}).status_code == 500
        assert flushed == [True]
        assert client.get("/tasks/1").json() == before
