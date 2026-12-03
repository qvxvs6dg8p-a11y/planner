import hmac
from typing import Annotated

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, Field, SecretStr
from sqlmodel import select

from app.auth import Database, invalid_credentials, issue_token, password_hash
from app.database.models import Student, StudentAccount
from app.schemas import DirectoryEntry

router = APIRouter(tags=["Вход"])


class Login(BaseModel):
    username: Annotated[str, Field(min_length=1, max_length=64)]
    password: Annotated[SecretStr, Field(min_length=1, max_length=128)]


class LoginResult(BaseModel):
    access_token: str
    token_type: str = "bearer"
    student: DirectoryEntry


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
    response.headers["Cache-Control"] = "no-store"
    return LoginResult(
        access_token=issue_token(student.id, request.app.state.signing_key),
        student=DirectoryEntry.model_validate(student),
    )
