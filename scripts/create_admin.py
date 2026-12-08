"""Create a separate local administrator. Run with python -m scripts.create_admin."""
import os
from getpass import getpass
from sqlmodel import Session, select
from app.auth import set_password
from app.database.db import engine
from app.database.models import Administrator, Student, StudentAccount
from seed import seed_demo


def main():
    username = os.getenv("PLANNER_ADMIN_LOGIN", "").strip().casefold() or input("Логин администратора: ").strip().casefold()
    password = os.getenv("PLANNER_ADMIN_PASSWORD") or getpass("Пароль администратора (12–128 символов): ")
    seed_demo()
    with Session(engine) as session:
        if session.exec(select(StudentAccount).where(StudentAccount.username == username)).first():
            raise SystemExit("Логин занят. Выберите отдельный логин администратора.")
        student = Student(name="Администратор")
        session.add(student)
        session.flush()
        set_password(session, student.id, username, password, commit=False)
        session.add(Administrator(student_id=student.id))
        session.commit()
    print("Администратор создан.")


if __name__ == "__main__":
    main()

