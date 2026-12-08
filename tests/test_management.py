from sqlmodel import Session, select
from app.database.models import Administrator, Activity
from test_api import client, database, payload


def test_role_boundary(client, database):
    assert client.get("/admin/overview").status_code == 403
    assert client.get("/admin/overview", headers={"Authorization":""}).status_code == 401
    assert client.patch("/admin/users/2",json={"name":"X"}).status_code == 403
    with Session(database) as db:
        db.add(Administrator(student_id=1))
        db.commit()
    data = client.get("/admin/overview").json()
    assert len(data["users"]) == 3 and data["tasks"] == 5
    assert any(e["status"] == 403 for e in data["events"])
    assert client.patch("/admin/users/2",json={"name":"Test user"}).status_code == 200
    subject = client.post("/subjects",json={"name":"Test subject"}).json()["id"]
    assert client.patch(f"/admin/subjects/{subject}",json={"name":"Revised"}).status_code == 200
    assert client.delete("/admin/subjects/1").status_code == 409
    assert client.delete(f"/admin/subjects/{subject}").status_code == 204


def test_actual_history(client, payload):
    original = client.get("/analytics").json()
    task = client.post("/tasks", json=payload).json()
    client.patch(f"/tasks/{task['id']}",json={"status":"Выполнена"})
    for period in ("day","week","month"):
        data = client.get("/analytics",params={"period":period}).json()
        assert data["done"] == original["done"]+1
        assert data["total"] == original["total"]+1
        assert data["series"][-1]["percent"] == data["percent"]
        assert data["series"][-1]["completions"] == 1


def test_register_and_malformed_json(client):
    import secrets
    data = {"name":"Test","username":"new-user","password":secrets.token_urlsafe(20)}
    assert client.post("/auth/register",json=data).status_code == 201
    assert client.post("/auth/register",json=data).status_code == 400
    assert client.post("/auth/login",json=data).json()["role"] == "User"
    assert client.post("/tasks",content="{",headers={"Content-Type":"application/json"}).status_code == 422


