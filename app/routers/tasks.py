from datetime import date
from typing import Annotated, Literal
from pydantic import BaseModel, StringConstraints
from fastapi import APIRouter, HTTPException
from sqlalchemy import case, func, text
from sqlmodel import select

from app.auth import Database, Owner
from app.database.models import Activity, Priority, Status, Student, Subject, Task
from app.schemas import DirectoryEntry, TaskCreate, TaskRead, TaskUpdate

router = APIRouter()
def find_task(session, task_id, owner):
    task = session.get(Task, task_id)
    if task is None or task.student_id != owner:
        raise HTTPException(404, "Задача с таким ID не найдена.")
    return task


def check_links(session, values, owner):
    if values.get("student_id", owner) != owner:
        raise HTTPException(403, "Задача должна принадлежать вашему аккаунту.")
    if "subject_id" in values and session.get(Subject, values["subject_id"]) is None:
        raise HTTPException(422, "Дисциплина с указанным ID отсутствует.")


@router.get("/students", response_model=list[DirectoryEntry], tags=["Справочники"])
def students(session: Database, owner: Owner):
    return session.exec(select(Student).where(Student.id == owner)).all()


@router.get("/subjects", response_model=list[DirectoryEntry], tags=["Справочники"])
def subjects(session: Database, _owner: Owner):
    return session.exec(select(Subject).order_by(Subject.id)).all()


class SubjectCreate(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


@router.post("/subjects", response_model=DirectoryEntry, status_code=201, tags=["Справочники"])
def create_subject(data: SubjectCreate, session: Database, _owner: Owner):
    session.execute(text("BEGIN IMMEDIATE"))
    existing = session.exec(select(Subject).where(func.casefold(Subject.name) == data.name.casefold())).first()
    if existing:
        raise HTTPException(409, "Такая дисциплина уже есть.")
    subject = Subject(name=data.name)
    session.add(subject)
    session.add(Activity(student_id=_owner, operation="subject.create", status=201))
    session.commit()
    session.refresh(subject)
    return subject


@router.get("/recommendation", response_model=TaskRead | None, tags=["Задачи"])
def recommendation(session: Database, owner: Owner):
    pending = session.exec(select(Task).where(Task.student_id == owner, Task.status != Status.done)).all()
    today = date.today()
    importance = {"Высокий": 1, "Средний": 0.5, "Низкий": 0}

    def rank(task):
        days = (task.due_date - today).days
        urgency = 1 - min(max(days, 0), 14) / 14
        score = 0.6 * urgency + 0.4 * importance[task.priority.value]
        return (-score, task.due_date, task.id)

    return min(pending, key=rank, default=None)


@router.get("/tasks", response_model=list[TaskRead], tags=["Задачи"])
def list_tasks(
    session: Database,
    owner: Owner,
    search: str | None = None,
    student_id: int | None = None,
    subject_id: int | None = None,
    status: Status | None = None,
    due_from: date | None = None,
    due_to: date | None = None,
    sort: Literal["due_date", "title", "priority"] = "due_date",
    descending: bool = False,
):
    if due_from and due_to and due_from > due_to:
        raise HTTPException(422, "Начало периода позже конца.")
    if student_id is not None and student_id != owner:
        raise HTTPException(403, "Доступны только задачи вашего аккаунта.")
    query = select(Task).where(Task.student_id == owner)
    if search and search.strip():
        query = query.where(func.casefold(Task.title).contains(search.strip().casefold(), autoescape=True))
    if subject_id is not None:
        query = query.where(Task.subject_id == subject_id)
    if status is not None:
        query = query.where(Task.status == status)
    if due_from:
        query = query.where(Task.due_date >= due_from)
    if due_to:
        query = query.where(Task.due_date <= due_to)
    priorities = case((Task.priority == Priority.high, 3), (Task.priority == Priority.normal, 2), else_=1)
    order = {"due_date": Task.due_date, "title": func.casefold(Task.title), "priority": priorities}[sort]
    return session.exec(query.order_by(order.desc() if descending else order, Task.id)).all()


@router.get("/tasks/{id}", response_model=TaskRead, tags=["Задачи"])
def get_task(id: int, session: Database, owner: Owner):
    return find_task(session, id, owner)


@router.post("/tasks", response_model=TaskRead, status_code=201, tags=["Задачи"])
def create_task(data: TaskCreate, session: Database, owner: Owner):
    check_links(session, data.model_dump(), owner)
    task = Task.model_validate(data)
    session.add(task)
    session.add(Activity(student_id=owner, operation="task.create", status=201,
                         total_delta=1, done_delta=int(task.status == Status.done)))
    session.commit()
    session.refresh(task)
    return task


@router.patch("/tasks/{id}", response_model=TaskRead, tags=["Задачи"])
def update_task(id: int, data: TaskUpdate, session: Database, owner: Owner):
    task = find_task(session, id, owner)
    changes = data.model_dump(exclude_unset=True)
    check_links(session, changes, owner)
    was_done = task.status == Status.done
    task.sqlmodel_update(changes)
    session.add(Activity(student_id=owner, operation="task.update", status=200,
                         done_delta=int(task.status == Status.done) - int(was_done)))
    session.add(task)
    session.commit()
    session.refresh(task)
    return task


@router.delete("/tasks/{id}", status_code=204, tags=["Задачи"])
def delete_task(id: int, session: Database, owner: Owner):
    task = find_task(session, id, owner)
    session.add(Activity(student_id=owner, operation="task.delete", status=204,
                         total_delta=-1, done_delta=-int(task.status == Status.done)))
    session.delete(task)
    session.commit()
