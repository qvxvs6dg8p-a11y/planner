import argparse
from getpass import getpass

from sqlmodel import Session, select

from app.auth import set_password
from app.database.db import engine
from app.database.models import Student
from seed import seed_demo


def main():
    parser = argparse.ArgumentParser(description="Управление локальными аккаунтами планировщика")
    parser.add_argument("student_id", nargs="?", type=int)
    parser.add_argument("username", nargs="?")
    args = parser.parse_args()
    if (args.student_id is None) != (args.username is None):
        parser.error("Укажите оба аргумента или запустите команду без аргументов для списка студентов.")
    seed_demo()
    with Session(engine) as session:
        if args.student_id is None:
            for student in session.exec(select(Student).order_by(Student.id)):
                print(f"{student.id}: {student.name}")
            return
        password = getpass("Новый пароль (12–128 символов): ")
        if password != getpass("Повторите пароль: "):
            parser.error("Пароли не совпадают.")
        try:
            set_password(session, args.student_id, args.username, password)
        except ValueError as error:
            parser.error(str(error))
    print("Аккаунт сохранён.")


if __name__ == "__main__":
    main()
