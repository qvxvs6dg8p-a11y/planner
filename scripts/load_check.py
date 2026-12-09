"""Repeatable read workload against a disposable, loopback-only planner."""
import argparse
from contextlib import closing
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
from statistics import mean
import sqlite3
import psutil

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
        children = psutil.Process(process.pid).children(recursive=True)
        for child in reversed(children):
            try:
                child.terminate()
            except psutil.NoSuchProcess:
                continue
        psutil.wait_procs(children, timeout=10)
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


async def workload(url, token, users, cycles, timeout, duration, process):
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
            while (time.perf_counter() < started_stage + duration if duration else len(observations) < cycles * len(targets)):
                endpoint, params = targets[len(observations) % len(targets)]
                started = time.perf_counter()
                try:
                    result = str((await client.get(endpoint, params=params)).status_code)
                except httpx.RequestError as error:
                    result = type(error).__name__
                observations.append((result, (time.perf_counter() - started) * 1000))
                if duration:
                    await asyncio.sleep(0.5)
            return observations

        started_stage = time.perf_counter()
        server = psutil.Process(process.pid)
        resources = []
        async def monitor():
            while True:
                processes = [server, *server.children(recursive=True)]
                resources.append((sum(sum(p.cpu_times()[:2]) for p in processes),
                                  sum(p.memory_info().rss for p in processes)))
                await asyncio.sleep(1)
        monitor_task = asyncio.create_task(monitor())
        batches = await asyncio.gather(*(user() for _ in range(users)))
        monitor_task.cancel()
        rows = [row for batch in batches for row in batch]
    elapsed = time.perf_counter() - started_stage
    latencies = sorted(ms for _, ms in rows)
    return dict(
        users=users, requests=len(rows), results=dict(Counter(code for code, _ in rows)),
        p95_ms=round(latencies[math.ceil(0.95 * len(rows)) - 1], 1),
        p99_ms=round(latencies[math.ceil(0.99 * len(rows)) - 1], 1),
        errors=sum(code != "200" for code, _ in rows),
        max_ms=round(latencies[-1], 1), elapsed_seconds=round(elapsed, 2),
        mean_ms=round(mean(latencies), 1), rps=round(len(rows)/elapsed, 2),
        error_percent=round(100*sum(code != "200" for code, _ in rows)/len(rows), 3),
        cpu_percent=round(100*(resources[-1][0]-resources[0][0])/elapsed, 1),
        peak_ram_mib=round(max(r[1] for r in resources)/2**20, 1),
    )


def run(levels, cycles, timeout, timed=False, output=None):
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
            rows = []
            for level in levels:
                duration = (60 if level <= 10 else 120 if level <= 25 else 180) if timed else 0
                row = asyncio.run(workload(url, token, level, cycles, timeout, duration, process))
                with closing(sqlite3.connect(path)) as db:
                    row["integrity"] = db.execute("pragma integrity_check").fetchone()[0]
                rows.append(row)
                print(json.dumps(row), flush=True)
                if output:
                    output.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
            return rows
        finally:
            stop_process(process)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--users", nargs="+", type=int, default=[5, 20, 50, 100, 150])
    parser.add_argument("--timed", action="store_true")
    parser.add_argument("--cycles", type=int, default=3)
    parser.add_argument("--timeout", type=float, default=5)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if min(args.users) < 1 or args.cycles < 1 or not args.timeout > 0:
        parser.error("Users, cycles and timeout must be positive")
    results = run(args.users, args.cycles, args.timeout, args.timed, args.output)
    report = json.dumps(results, indent=2)
    print(report)
    return int(any(row["results"].get("200", 0) != row["requests"] for row in results))


if __name__ == "__main__":
    raise SystemExit(main())
