import hashlib
import hmac
import secrets
import time
from typing import Annotated

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlmodel import Session, select

from app.database.db import get_session
from app.database.models import Student, StudentAccount

Database = Annotated[Session, Depends(get_session)]
bearer = HTTPBearer(auto_error=False)
SESSION_SECONDS = 8 * 60 * 60
PASSWORD_ITERATIONS = 600_000


def password_hash(password, salt):
    return hashlib.pbkdf2_hmac(
        "sha256", password.encode(), bytes.fromhex(salt), PASSWORD_ITERATIONS,
    ).hex()


def set_password(session, student_id, username, password):
    username = username.strip().casefold()
    if not username or len(username) > 64 or not 12 <= len(password) <= 128:
        raise ValueError("Укажите логин до 64 символов и пароль длиной 12–128 символов.")
    if session.get(Student, student_id) is None:
        raise ValueError("Студент с таким ID не найден.")
    existing = session.exec(select(StudentAccount).where(StudentAccount.username == username)).first()
    if existing and existing.student_id != student_id:
        raise ValueError("Логин уже занят.")
    account = session.get(StudentAccount, student_id) or StudentAccount(student_id=student_id)
    account.username = username
    account.password_salt = secrets.token_hex(16)
    account.password_hash = password_hash(password, account.password_salt)
    session.add(account)
    session.commit()


def invalid_credentials():
    return HTTPException(401, "Войдите в свой аккаунт.", headers={"WWW-Authenticate": "Bearer"})


def sign(payload, key):
    return hmac.new(key, payload.encode(), "sha256").hexdigest()


def issue_token(student_id, key):
    payload = f"{student_id}.{int(time.time()) + SESSION_SECONDS}"
    return f"{payload}.{sign(payload, key)}"


def current_student(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
):
    token = credentials.credentials if credentials else ""
    if not token.isascii() or len(token) > 128:
        raise invalid_credentials()
    try:
        student, expires, signature = token.split(".")
        student_id, expires_at = int(student), int(expires)
    except ValueError:
        raise invalid_credentials() from None
    expected = sign(f"{student}.{expires}", request.app.state.signing_key)
    if not hmac.compare_digest(signature, expected) or expires_at <= int(time.time()):
        raise invalid_credentials()
    return student_id


Owner = Annotated[int, Depends(current_student)]
