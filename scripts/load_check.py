"""Repeatable read workload against a disposable, loopback-only planner."""
import argparse
import asyncio
from collections import Counter
import json
import math
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import tempfile
import time

import httpx
from sqlmodel import Session

from app.auth import set_password
from app.database.db import make_engine
from seed import seed_demo


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def stop_process(process):
    if process.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], capture_output=True)
    if process.poll() is None:
        process.terminate()
    process.wait(timeout=10)


def wait_until_ready(client, process):
    for _ in range(100):
        if process.poll() is not None:
            raise RuntimeError(f"Uvicorn stopped with code {process.returncode}")
        try:
            if client.get("/").is_success:
                return
        except httpx.RequestError:
            pass
        time.sleep(0.1)
    raise RuntimeError("Uvicorn did not answer on localhost")


async def workload(url, token, users, cycles, timeout):
    limits = httpx.Limits(max_connections=users, max_keepalive_connections=users)
    headers = {"Authorization": f"Bearer {token}"}
    targets = (
        ("/tasks", {}),
        ("/tasks/1", {}),
        ("/tasks", {"subject_id": 1, "search": "диаграмму"}),
    )
    async with httpx.AsyncClient(
        base_url=url, headers=headers, limits=limits, timeout=timeout, trust_env=False,
    ) as client:
        async def user():
            observations = []
            for endpoint, params in targets * cycles:
                started = time.perf_counter()
                try:
                    result = str((await client.get(endpoint, params=params)).status_code)
                except httpx.RequestError as error:
                    result = type(error).__name__
                observations.append((result, (time.perf_counter() - started) * 1000))
            return observations

        started = time.perf_counter()
        batches = await asyncio.gather(*(user() for _ in range(users)))
        rows = [row for batch in batches for row in batch]
    elapsed = time.perf_counter() - started
    latencies = sorted(ms for _, ms in rows)
    return dict(
        users=users, requests=len(rows), results=dict(Counter(code for code, _ in rows)),
        p95_ms=round(latencies[math.ceil(0.95 * len(rows)) - 1], 1),
        max_ms=round(latencies[-1], 1), elapsed_seconds=round(elapsed, 2),
    )


def run(levels, cycles, timeout):
    with tempfile.TemporaryDirectory(prefix="planner-load-") as directory:
        path = Path(directory) / "test.db"
        bind = make_engine(path)
        seed_demo(bind)
        password = secrets.token_urlsafe(24)
        with Session(bind) as session:
            set_password(session, 1, "load-user", password)
        bind.dispose()
        port = free_port()
        env = os.environ | {"DATABASE_PATH": str(path), "SQL_ECHO": "0"}
        arguments = [
            sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1",
            "--port", str(port), "--no-access-log",
        ]
        process = subprocess.Popen(arguments, env=env)
        url = f"http://127.0.0.1:{port}"
        try:
            with httpx.Client(base_url=url, timeout=timeout, trust_env=False) as client:
                wait_until_ready(client, process)
                response = client.post("/auth/login", json={"username": "load-user", "password": password})
                response.raise_for_status()
                token = response.json()["access_token"]
            return [asyncio.run(workload(url, token, level, cycles, timeout)) for level in levels]
        finally:
            stop_process(process)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--users", nargs="+", type=int, default=[5, 20, 50, 100])
    parser.add_argument("--cycles", type=int, default=3)
    parser.add_argument("--timeout", type=float, default=5)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if min(args.users) < 1 or args.cycles < 1 or not args.timeout > 0:
        parser.error("Users, cycles and timeout must be positive")
    results = run(args.users, args.cycles, args.timeout)
    report = json.dumps(results, indent=2)
    print(report)
    if args.output:
        args.output.write_text(report + "\n", encoding="utf-8")
    return int(any(row["results"].get("200", 0) != row["requests"] for row in results))


if __name__ == "__main__":
    raise SystemExit(main())
