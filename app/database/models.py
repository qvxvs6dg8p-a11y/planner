from datetime import date, datetime, timezone
from enum import Enum

from sqlmodel import Field, Relationship, SQLModel


class Priority(str, Enum):
    low = "Низкий"
    normal = "Средний"
    high = "Высокий"


class Status(str, Enum):
    open = "К выполнению"
    active = "В работе"
    done = "Выполнена"


class Student(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    name: str
    tasks: list["Task"] = Relationship(back_populates="student")


class Subject(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    name: str
    tasks: list["Task"] = Relationship(back_populates="subject")


class StudentAccount(SQLModel, table=True):
    __tablename__ = "student_account"

    student_id: int = Field(primary_key=True, foreign_key="student.id")
    username: str = Field(unique=True)
    password_salt: str
    password_hash: str


class Administrator(SQLModel, table=True):
    student_id: int = Field(primary_key=True, foreign_key="student_account.student_id")


class Activity(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    student_id: int | None = Field(default=None, foreign_key="student.id", index=True)
    at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc), index=True)
    operation: str
    status: int
    total_delta: int = 0
    done_delta: int = 0


class Task(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    title: str
    description: str = ""
    student_id: int = Field(foreign_key="student.id", index=True)
    subject_id: int = Field(foreign_key="subject.id", index=True)
    due_date: date = Field(index=True)
    priority: Priority = Priority.normal
    status: Status = Status.open

    student: Student = Relationship(back_populates="tasks")
    subject: Subject = Relationship(back_populates="tasks")
