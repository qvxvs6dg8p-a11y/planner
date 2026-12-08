import os
from pathlib import Path

from fastapi import Depends, Request
from sqlalchemy import event
from sqlalchemy.pool import QueuePool
from sqlmodel import Session, SQLModel, create_engine

from app.database import models  # Регистрирует таблицы до вызова create_all.

DEFAULT_PATH = Path(__file__).resolve().parents[2] / "database.db"


def make_engine(path):
    engine = create_engine(
        f"sqlite:///{Path(path).as_posix()}",
        connect_args={"check_same_thread": False},
        poolclass=QueuePool,
        pool_size=16,
        max_overflow=32,
        hide_parameters=True,
        echo=os.getenv("SQL_ECHO") == "1",
    )

    @event.listens_for(engine, "connect")
    def configure_sqlite(connection, _):
        connection.execute("PRAGMA foreign_keys = ON")
        # Встроенный lower() SQLite учитывает регистр только для латиницы.
        connection.create_function("casefold", 1, str.casefold, deterministic=True)

    return engine


engine = make_engine(os.getenv("DATABASE_PATH", DEFAULT_PATH))


def init_db(bind=engine):
    with bind.connect() as connection:
        connection.exec_driver_sql("PRAGMA journal_mode=WAL")
    SQLModel.metadata.create_all(bind)


async def database_slot(request: Request):
    # Queue in the event loop before occupying a worker thread or DB connection.
    async with request.app.state.database_slots:
        yield


def get_session(request: Request, _slot=Depends(database_slot)):
    with Session(request.app.state.database) as session:
        yield session
