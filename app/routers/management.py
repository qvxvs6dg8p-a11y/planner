from collections import defaultdict
from datetime import date, timedelta, timezone
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import select

from app.auth import Database, Owner
from app.database.models import Activity, Administrator, Status, Student, StudentAccount, Subject, Task
from app.routers.auth import ProfileUpdate
from app.routers.tasks import SubjectCreate

router = APIRouter()


def require_admin(owner: Owner, session: Database):
    if not session.get(Administrator, owner):
        raise HTTPException(403, "Требуется роль администратора.")
    return owner


Admin = Annotated[int, Depends(require_admin)]


@router.get("/analytics")
def analytics(owner: Owner, session: Database, period: Literal["day","week","month"] = "day"):
    tasks = session.exec(select(Task).where(Task.student_id == owner)).all()
    events = session.exec(select(Activity).where(Activity.student_id == owner).order_by(Activity.id)).all()
    today = date.today()
    total = len(tasks)
    done = sum(t.status == Status.done for t in tasks)
    history = defaultdict(lambda: dict(activity=0, completions=0, total_delta=0, done_delta=0))
    def bucket(day):
        if period == "month":
            return day.replace(day=1)
        if period == "week":
            return day - timedelta(days=day.weekday())
        return day
    for event in events:
        day = event.at.replace(tzinfo=timezone.utc).astimezone().date()
        row = history[bucket(day)]
        row["activity"] += 1
        row["completions"] += max(0, event.done_delta)
        row["total_delta"] += event.total_delta
        row["done_delta"] += event.done_delta
    history[bucket(today)]
    count = total - sum(r["total_delta"] for r in history.values())
    finished = done - sum(r["done_delta"] for r in history.values())
    series = []
    for day, row in sorted(history.items()):
        count += row["total_delta"]
        finished += row["done_delta"]
        series.append(dict(period=day, activity=row["activity"], completions=row["completions"],
                           percent=round(100*finished/count,1) if count else 0))
    return dict(total=total, done=done, pending=total-done,
                overdue=sum(t.status != Status.done and t.due_date < today for t in tasks),
                percent=round(100*done/total,1) if total else 0, series=series)


@router.get("/admin/overview")
def overview(session: Database, admin: Admin):
    users = session.exec(select(Student).order_by(Student.id)).all()
    admins = set(session.exec(select(Administrator.student_id)).all())
    accounts = {a.student_id:a.username for a in session.exec(select(StudentAccount)).all()}
    return dict(users=[dict(id=u.id,name=u.name,login=accounts.get(u.id),role="Admin" if u.id in admins else "User") for u in users],
                tasks=len(session.exec(select(Task.id)).all()),
                subjects=len(session.exec(select(Subject.id)).all()),
                events=session.exec(select(Activity).order_by(Activity.id.desc()).limit(200)).all())


@router.patch("/admin/users/{student_id}")
def rename_user(student_id: int, data: ProfileUpdate, session: Database, admin: Admin):
    student = session.get(Student, student_id)
    if student is None:
        raise HTTPException(404, "Студент не найден.")
    student.name = data.name
    session.add(Activity(student_id=admin,operation="admin.user.rename",status=200))
    session.commit()
    return {"id":student_id,"name":data.name}


@router.patch("/admin/subjects/{subject_id}")
def rename_subject(subject_id: int, data: SubjectCreate, session: Database, admin: Admin):
    from sqlalchemy import func, text
    session.execute(text("BEGIN IMMEDIATE"))
    subject = session.get(Subject, subject_id)
    if subject is None:
        raise HTTPException(404, "Дисциплина не найдена.")
    duplicate = session.exec(select(Subject.id).where(Subject.id != subject_id,func.casefold(Subject.name)==data.name.casefold())).first()
    if duplicate:
        raise HTTPException(409, "Название занято.")
    subject.name = data.name
    session.add(Activity(student_id=admin,operation="admin.subject.rename",status=200))
    session.commit()
    return {"id":subject_id,"name":data.name}


@router.delete("/admin/subjects/{subject_id}", status_code=204)
def remove_subject(subject_id: int, session: Database, admin: Admin):
    from sqlalchemy import text
    session.execute(text("BEGIN IMMEDIATE"))
    subject = session.get(Subject,subject_id)
    if subject is None:
        raise HTTPException(404, "Дисциплина не найдена.")
    if session.exec(select(Task.id).where(Task.subject_id==subject_id)).first():
        raise HTTPException(409, "Дисциплина используется в задачах.")
    session.delete(subject)
    session.add(Activity(student_id=admin,operation="admin.subject.delete",status=204))
    session.commit()

