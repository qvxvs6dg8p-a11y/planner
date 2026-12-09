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
    widget(web.button, "Задачи").click().run()
    assert not web.exception
    assert len(web.dataframe[0].value) == 3

    widget(web.button, "Добавить задачу").click().run()
    widget(web.text_input, "Название").set_value("Учебная запись для проверки")
    widget(web.button, "Создать задачу").click().run()
    table = web.dataframe[0].value
    task_id = int(table.loc[table["Задача"] == "Учебная запись для проверки", "№"].iloc[0])
    widget(web.button, "Учебная запись для проверки").click().run()
    widget(web.text_input, "Название").set_value("Обновлённая учебная запись")
    widget(web.button, "Сохранить изменения").click().run()
    assert not web.exception
    widget(web.button, "К задачам").click().run()

    monkeypatch.setattr("st_keyup.st_keyup", lambda *_args, **_kwargs: "ОБНОВЛЁННАЯ")
    web.run()
    table = web.dataframe[0].value
    assert list(table["№"]) == [task_id]
    widget(web.button, "Обновлённая учебная запись").click().run()
    assert widget(web.button, "Удалить окончательно").disabled
    web.checkbox[0].check().run()
    widget(web.button, "Удалить окончательно").click().run()
    assert any("Задач по выбранным условиям нет" in row.value for row in web.info)


def test_sign_out(web):
    sign_in(web, PASSWORD)
    widget(web.button, "Профиль").click().run()
    widget(web.button, "Выйти").click().run()
    assert not web.dataframe and widget(web.button, "Войти")


def test_profile_update_and_password_change(web):
    sign_in(web, PASSWORD)
    widget(web.button, "Профиль").click().run()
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
    widget(web.button, "Задачи").click().run()
    today = date.today()
    next_monday = today + timedelta(days=7 - today.weekday())
    widget(web.button, "Добавить задачу").click().run()
    widget(web.text_input, "Название").set_value("Практикум <SQL>")
    widget(web.date_input, "Срок сдачи").set_value(next_monday)
    widget(web.button, "Создать задачу").click().run()
    widget(web.button, "Расписание").click().run()
    widget(web.button, "Неделя →").click().run()
    web.button(key=f"week_{next_monday}").click().run()
    assert widget(web.button, "Практикум <SQL>")
    widget(web.button, "Месяц →").click().run()
    assert web.session_state.schedule_day.month != next_monday.month
    widget(web.button, "← Месяц").click().run()
    web.button(key=f"month_{next_monday}").click().run()
    assert widget(web.button, "Практикум <SQL>")
    widget(web.button, "К сегодняшнему дню").click().run()
    assert web.session_state.schedule_day == today
    widget(web.button, "Аналитика").click().run()
    widget(web.button, "Прогресс по дисциплинам").click().run()
    bars = [item.proto.text for item in web.get("progress")]
    assert "Базы данных · выполнено 0 из 2" in bars
    assert "Математический анализ · выполнено 1 из 1" in bars

def test_today_actions(web):
    sign_in(web, PASSWORD)
    overdue = next(button for button in web.button if (button.key or "").startswith("move_"))
    task_id = overdue.key.split("_")[1]
    overdue.click().run()
    widget(web.button, "Задачи").click().run()
    web.button(key=f"open_{task_id}").click().run()
    assert widget(web.date_input, "Срок сдачи").value == date.today() + timedelta(days=1)
    widget(web.button, "К задачам").click().run()
    web.button(key=f"done_{task_id}").click().run()
    web.button(key=f"open_{task_id}").click().run()
    assert widget(web.selectbox, "Статус").value == "Выполнена"
