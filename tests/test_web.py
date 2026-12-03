import socket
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
    widget(web.sidebar.button, "Выйти").click().run()
    assert not web.dataframe and widget(web.button, "Войти")
