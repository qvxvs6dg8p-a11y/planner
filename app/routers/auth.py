import hmac
import secrets
from typing import Annotated

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, SecretStr, StringConstraints
from sqlalchemy import update
from sqlmodel import select

from app.auth import Database, Owner, invalid_credentials, issue_token, password_hash, set_password
from app.database.models import Activity, Administrator, Student, StudentAccount
from app.schemas import DirectoryEntry

router = APIRouter(tags=["Вход"])


class Login(BaseModel):
    username: Annotated[str, Field(min_length=1, max_length=64)]
    password: Annotated[SecretStr, Field(min_length=1, max_length=128)]


class LoginResult(BaseModel):
    role: str
    access_token: str
    token_type: str = "bearer"
    student: DirectoryEntry


class ProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class PasswordUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    current_password: Annotated[SecretStr, Field(min_length=1, max_length=128)]
    new_password: Annotated[SecretStr, Field(min_length=12, max_length=128)]


class Registration(Login):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    password: Annotated[SecretStr, Field(min_length=12, max_length=128)]


@router.post("/auth/register", status_code=201, response_model=DirectoryEntry)
def register(data: Registration, session: Database):
    from sqlalchemy import text
    session.execute(text("BEGIN IMMEDIATE"))
    student = Student(name=data.name)
    session.add(student)
    session.flush()
    try:
        set_password(session, student.id, data.username, data.password.get_secret_value(), commit=False)
    except ValueError as error:
        session.rollback()
        raise HTTPException(400, str(error)) from None
    session.add(Activity(student_id=student.id, operation="auth.register", status=201))
    session.commit()
    return student


@router.post("/auth/login", response_model=LoginResult)
def login(data: Login, request: Request, response: Response, session: Database):
    username = data.username.strip().casefold()
    account = session.exec(select(StudentAccount).where(StudentAccount.username == username)).first()
    salt = account.password_salt if account else "00" * 16
    expected = account.password_hash if account else "00" * 32
    matches = hmac.compare_digest(expected, password_hash(data.password.get_secret_value(), salt))
    if not matches or account is None:
        raise invalid_credentials()
    student = session.get(Student, account.student_id)
    session.add(Activity(student_id=student.id, operation="auth.login", status=200))
    session.commit()
    response.headers["Cache-Control"] = "no-store"
    return LoginResult(
        role="Admin" if session.get(Administrator, student.id) else "User",
        access_token=issue_token(account, request.app.state.signing_key),
        student=DirectoryEntry.model_validate(student),
    )


@router.patch("/auth/profile", response_model=DirectoryEntry)
def update_profile(data: ProfileUpdate, session: Database, owner: Owner):
    student = session.get(Student, owner)
    student.name = data.name
    session.commit()
    session.refresh(student)
    return student


@router.put("/auth/password", status_code=204)
def change_password(data: PasswordUpdate, session: Database, owner: Owner):
    account = session.get(StudentAccount, owner)
    current = data.current_password.get_secret_value()
    new = data.new_password.get_secret_value()
    old_hash = account.password_hash
    if not hmac.compare_digest(password_hash(current, account.password_salt), old_hash):
        raise HTTPException(400, "Текущий пароль указан неверно.")
    if current == new:
        raise HTTPException(400, "Новый пароль должен отличаться от текущего.")
    salt = secrets.token_hex(16)
    changed = session.execute(
        update(StudentAccount)
        .where(StudentAccount.student_id == owner, StudentAccount.password_hash == old_hash)
        .values(password_salt=salt, password_hash=password_hash(new, salt))
    )
    if changed.rowcount != 1:
        raise invalid_credentials()
    session.commit()
