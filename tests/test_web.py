import socket
from datetime import date, timedelta
from threading import Thread
import time

import httpx
import pytest
from sqlmodel import Session
from streamlit.testing.v1 import AppTest
import uvicorn

from app.auth import set_password
from app.database.db import make_engine
from app.main import create_app
from seed import seed_demo

PASSWORD = "test-only-web-account"


@pytest.fixture
def web(tmp_path, monkeypatch):
    bind = make_engine(tmp_path / "web.db")
    seed_demo(bind)
    with Session(bind) as session:
        set_password(session, 1, "streamlit-test", PASSWORD)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    monkeypatch.setenv("BACKEND_URL", url)
    server = uvicorn.Server(uvicorn.Config(create_app(bind), host="127.0.0.1", port=port))
    worker = Thread(target=server.run, daemon=True)
    worker.start()
    try:
        for _ in range(100):
            if server.started:
                break
            time.sleep(.05)
        assert httpx.get(url, timeout=2, trust_env=False).status_code == 200
        yield AppTest.from_file("app/frontend/ui.py", default_timeout=20).run()
    finally:
        server.should_exit = True
        worker.join(timeout=5)
        bind.dispose()


def widget(items, label):
    return next(item for item in items if item.label == label)


def sign_in(web, password):
    widget(web.text_input, "Логин").set_value("streamlit-test")
    widget(web.text_input, "Пароль").set_value(password)
    widget(web.button, "Войти").click().run()


def test_sign_in_and_task_rerun(web, monkeypatch):
    sign_in(web, "wrong")
    assert any("Проверьте логин и пароль" in item.value for item in web.error)
    sign_in(web, PASSWORD)
    widget(web.radio, "Навигация").set_value("tasks").run()
    assert not web.exception
    assert len(web.dataframe[0].value) == 3

    add = next(item for item in web.expander if item.label == "Добавить задачу")
    widget(add.text_input, "Название").set_value("Учебная запись для проверки")
    widget(web.button, "Создать задачу").click().run()
    table = web.dataframe[0].value
    task_id = int(table.loc[table["Задача"] == "Учебная запись для проверки", "№"].iloc[0])
    widget(web.selectbox, "Выберите задачу").select(task_id).run()
    edit = next(item for item in web.expander if item.label == "Редактировать задачу")
    widget(edit.text_input, "Название").set_value("Обновлённая учебная запись")
    widget(web.button, "Сохранить изменения").click().run()
    assert not web.exception
    assert widget(web.selectbox, "Выберите задачу").value == task_id

    monkeypatch.setattr("st_keyup.st_keyup", lambda *_args, **_kwargs: "ОБНОВЛЁННАЯ")
    web.run()
    table = web.dataframe[0].value
    assert list(table["№"]) == [task_id]
    assert widget(web.button, "Удалить окончательно").disabled
    web.checkbox[0].check().run()
    widget(web.button, "Удалить окончательно").click().run()
    assert any("Задач по выбранным условиям нет" in row.value for row in web.info)


def test_sign_out(web):
    sign_in(web, PASSWORD)
    widget(web.radio, "Навигация").set_value("profile").run()
    widget(web.button, "Выйти").click().run()
    assert not web.dataframe and widget(web.button, "Войти")


def test_profile_update_and_password_change(web):
    sign_in(web, PASSWORD)
    widget(web.radio, "Навигация").set_value("profile").run()
    widget(web.text_input, "Имя в профиле").set_value("Новое имя")
    widget(web.button, "Сохранить имя").click().run()
    assert any(item.value == "Новое имя" for item in web.text)

    new_password = "new-web-password-456"
    for current, confirmation, message in [
        (PASSWORD, "different-password", "Новые пароли не совпадают."),
        ("wrong-password", new_password, "Текущий пароль указан неверно."),
    ]:
        widget(web.text_input, "Текущий пароль").set_value(current)
        widget(web.text_input, "Новый пароль").set_value(new_password)
        widget(web.text_input, "Повтори новый пароль").set_value(confirmation)
        widget(web.button, "Изменить пароль").click().run()
        assert any(item.value == message for item in web.error)

    widget(web.text_input, "Текущий пароль").set_value(PASSWORD)
    widget(web.text_input, "Новый пароль").set_value(new_password)
    widget(web.text_input, "Повтори новый пароль").set_value(new_password)
    widget(web.button, "Изменить пароль").click().run()
    assert widget(web.button, "Войти")
    assert "account" not in web.session_state
    assert any("Пароль изменён" in item.value for item in web.success)


def test_week_selection_and_subject_progress(web):
    sign_in(web, PASSWORD)
    widget(web.radio, "Навигация").set_value("tasks").run()
    today = date.today()
    next_monday = today + timedelta(days=7 - today.weekday())
    add = next(item for item in web.expander if item.label == "Добавить задачу")
    widget(add.text_input, "Название").set_value("Практикум <SQL>")
    widget(add.date_input, "Срок сдачи").set_value(next_monday)
    widget(web.button, "Создать задачу").click().run()
    widget(web.radio, "Навигация").set_value("schedule").run()
    agenda = lambda: next(item.proto.body for item in web.get("html") if '<div class="planner-week">' in item.proto.body)
    assert "Практикум" not in agenda()
    widget(web.radio, "Период расписания").set_value("Следующая неделя").run()
    assert "Практикум &lt;SQL&gt;" in agenda()
    widget(web.radio, "Навигация").set_value("progress").run()
    bars = [item.proto.text for item in web.get("progress")]
    assert "Базы данных · выполнено 0 из 2" in bars
    assert "Математический анализ · выполнено 1 из 1" in bars
