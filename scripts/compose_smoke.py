"""Build and verify Compose using an isolated project name and database volume."""
import json
import os
import secrets
import subprocess

import httpx

from scripts.load_check import free_port


def verify():
    project = f"planner-check-{secrets.token_hex(4)}"
    api_port, ui_port = free_port(), free_port()
    while ui_port == api_port:
        ui_port = free_port()
    env = os.environ | {"PLANNER_API_PORT": str(api_port), "PLANNER_UI_PORT": str(ui_port)}
    prefix = ["docker", "compose", "--project-name", project]

    def compose(*args, input_text=None):
        subprocess.run([*prefix, *args], env=env, input=input_text, text=True, check=True)

    def expect(response, status):
        if response.status_code != status:
            raise RuntimeError(f"Unexpected status {response.status_code} for {response.request.url}")
        return response

    password = secrets.token_urlsafe(24)
    setup_account = (
        "import sys; from sqlmodel import Session; from app.auth import set_password; "
        "from app.database.db import engine; "
        "session=Session(engine); set_password(session, 1, 'compose-check', sys.stdin.read()); session.close()"
    )
    api_url = f"http://127.0.0.1:{api_port}"
    ui_url = f"http://127.0.0.1:{ui_port}"

    try:
        compose("config", "--quiet")
        compose("up", "--build", "--wait")
        compose("ps")
        compose("exec", "-T", "backend", "python", "-c", setup_account, input_text=password)
        compose(
            "exec", "-T", "frontend", "python", "-c",
            "import os, requests; requests.get(os.environ['BACKEND_URL']+'/', timeout=5).raise_for_status()",
        )
        with httpx.Client(base_url=api_url, timeout=10, trust_env=False) as client:
            def sign_in():
                reply = expect(client.post("/auth/login", json={"username": "compose-check", "password": password}), 200)
                client.headers["Authorization"] = f"Bearer {reply.json()['access_token']}"

            expect(httpx.get(f"{ui_url}/_stcore/health", timeout=5, trust_env=False), 200)
            expect(client.get("/docs"), 200)
            expect(client.get("/tasks"), 401)
            sign_in()
            data = {"student_id": 1, "subject_id": 1, "title": "Compose smoke", "due_date": "2026-12-10"}
            task = expect(client.post("/tasks", json=data), 201).json()
            path = f"/tasks/{task['id']}"
            compose("down")
            compose("up", "--wait")
            sign_in()
            assert expect(client.get(path), 200).json() == task
            expect(client.delete(path), 204)
            expect(client.get(path), 404)
        print(json.dumps({"compose": "pass", "persisted_task": task["id"]}))
    finally:
        subprocess.run([*prefix, "down", "--volumes"], env=env, check=False)


if __name__ == "__main__":
    verify()
