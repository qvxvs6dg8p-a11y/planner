from datetime import date
from fastapi import APIRouter, HTTPException
from sqlalchemy import func
from sqlmodel import select

from app.auth import Database, Owner
from app.database.models import Status, Student, Subject, Task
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
    return session.exec(query.order_by(Task.due_date, Task.id)).all()


@router.get("/tasks/{id}", response_model=TaskRead, tags=["Задачи"])
def get_task(id: int, session: Database, owner: Owner):
    return find_task(session, id, owner)


@router.post("/tasks", response_model=TaskRead, status_code=201, tags=["Задачи"])
def create_task(data: TaskCreate, session: Database, owner: Owner):
    check_links(session, data.model_dump(), owner)
    task = Task.model_validate(data)
    session.add(task)
    session.commit()
    session.refresh(task)
    return task


@router.patch("/tasks/{id}", response_model=TaskRead, tags=["Задачи"])
def update_task(id: int, data: TaskUpdate, session: Database, owner: Owner):
    task = find_task(session, id, owner)
    changes = data.model_dump(exclude_unset=True)
    check_links(session, changes, owner)
    task.sqlmodel_update(changes)
    session.add(task)
    session.commit()
    session.refresh(task)
    return task


@router.delete("/tasks/{id}", status_code=204, tags=["Задачи"])
def delete_task(id: int, session: Database, owner: Owner):
    task = find_task(session, id, owner)
    session.delete(task)
    session.commit()
