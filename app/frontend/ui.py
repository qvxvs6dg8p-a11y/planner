import calendar
import os
from datetime import date, timedelta
from html import escape
from pathlib import Path

import requests
import streamlit as st
from st_keyup import st_keyup

BASE_URL = os.getenv("BACKEND_URL", "http://localhost:8000").rstrip("/")
STATUSES = ["К выполнению", "В работе", "Выполнена"]
PRIORITIES = ["Низкий", "Средний", "Высокий"]

st.set_page_config(page_title="Учебный планировщик", page_icon="📅", layout="wide",
                   initial_sidebar_state="collapsed")

WEEKDAYS = ("Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс")
MONTHS = ("Январь", "Февраль", "Март", "Апрель", "Май", "Июнь",
          "Июль", "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь")
DAYS = ("Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота", "Воскресенье")


def month_calendar(today):
    cells = [f'<span class="weekday">{day}</span>' for day in WEEKDAYS]
    for week in calendar.Calendar().monthdayscalendar(today.year, today.month):
        for day in week:
            tag = "strong" if day == today.day else "span"
            cells.append(f"<{tag}>{day or ''}</{tag}>")
    st.html(f"""
        <section class="planner-month" id="month" aria-label="Календарь на текущий месяц">
          <h2>{MONTHS[today.month - 1]} {today.year}</h2>
          <div class="grid">{''.join(cells)}</div>
        </section>""")


def weekly_agenda(tasks, subjects, today):
    st.subheader("Расписание сдач", anchor="schedule")
    periods = ["Прошлая неделя", "Эта неделя", "Следующая неделя"]
    period = st.radio("Период расписания", periods, index=1, horizontal=True,
                      label_visibility="collapsed")
    monday = today - timedelta(days=today.weekday()) + timedelta(weeks=periods.index(period) - 1)
    days = [monday + timedelta(days=i) for i in range(7)]
    st.caption(f"{days[0]:%d.%m.%Y} — {days[-1]:%d.%m.%Y} · все задачи со сроком на неделе")
    cards = []
    total = 0
    for weekday, day in zip(WEEKDAYS, days):
        entries = []
        for task in tasks:
            if task["due_date"] != day.isoformat():
                continue
            total += 1
            state = task["status"]
            css = "done" if state == "Выполнена" else "late" if day < today else "open"
            entries.append(f'<li class="{css}"><b>{escape(task["title"])}</b>'
                           f'<small>{escape(subjects[task["subject_id"]])}</small>'
                           f'<small>{state if css != "late" else "Просрочена"}</small></li>')
        highlight = ' class="today"' if day == today else ""
        today_text = 'Сегодня' if day == today else ''
        cards.append(f'<section{highlight}><b>{weekday} {day:%d.%m}</b><small>{today_text}</small>'
                     f'<ul>{"".join(entries)}</ul></section>')
    st.html('<div class="planner-week">' + "".join(cards) + "</div>")
    if not total:
        st.caption("На эту неделю сдач пока нет.")


def subject_progress(tasks, subjects):
    st.subheader("Прогресс по дисциплинам", anchor="progress")
    for subject_id, name in subjects.items():
        assigned = [t for t in tasks if t["subject_id"] == subject_id]
        if assigned:
            done = sum(t["status"] == "Выполнена" for t in assigned)
            st.progress(done / len(assigned), text=f"{name} · выполнено {done} из {len(assigned)}")
    if not tasks:
        st.caption("После добавления задачи здесь появится её дисциплина.")


def api(method, path, *, form_error=False, **kwargs):
    account = st.session_state.get("account")
    headers = {"Authorization": f"Bearer {account['access_token']}"} if account else {}
    try:
        response = requests.request(method, BASE_URL + path, headers=headers, timeout=5, **kwargs)
        response.raise_for_status()
    except requests.HTTPError as error:
        code = error.response.status_code
        if code == 401 and account:
            del st.session_state["account"]
            saved("Сеанс завершён. Войдите снова.")
        elif code == 401:
            st.error("Проверьте логин и пароль.")
        elif code == 404:
            st.error("Задача уже удалена. Обновите страницу.")
        elif code == 409:
            st.error(error.response.json().get("detail", "Конфликт данных."))
        elif code == 422:
            st.error("Проверьте название, даты и выбранные значения.")
        elif code == 400 and path == "/auth/password":
            st.error(error.response.json()["detail"])
        else:
            st.error(f"Сервер вернул ошибку {code}. Попробуйте ещё раз.")
        if form_error:
            return None
        st.stop()
    except requests.RequestException:
        st.error("Не удалось связаться с сервером. Проверьте, запущен ли FastAPI.")
        st.button("Повторить загрузку")
        st.stop()
    if response.status_code != 204:
        return response.json()
    return True


def saved(message):
    st.session_state["notice"] = message
    st.rerun()


def profile(account):
    st.subheader("Профиль", anchor="profile")
    with st.expander("Изменить имя"):
        with st.form("profile_name"):
            name = st.text_input("Имя в профиле", value=account["student"]["name"], max_chars=100)
            if st.form_submit_button("Сохранить имя", type="primary"):
                if not name.strip():
                    st.error("Введите имя.")
                else:
                    updated = api("PATCH", "/auth/profile", form_error=True, json={"name": name.strip()})
                    if updated:
                        account["student"] = updated
                        saved("Имя профиля сохранено.")
    with st.expander("Поменять пароль"):
        with st.form("profile_password", clear_on_submit=True):
            current = st.text_input("Текущий пароль", type="password", max_chars=128)
            new = st.text_input("Новый пароль", type="password", max_chars=128, help="От 12 до 128 символов.")
            confirmation = st.text_input("Повтори новый пароль", type="password", max_chars=128)
            if st.form_submit_button("Изменить пароль", type="primary"):
                if not current or len(new) < 12:
                    st.error("Введи текущий пароль и новый пароль длиной от 12 символов.")
                elif new != confirmation:
                    st.error("Новые пароли не совпадают.")
                elif api("PUT", "/auth/password", form_error=True,
                         json={"current_password": current, "new_password": new}):
                    del st.session_state["account"]
                    saved("Пароль изменён. Войди с новым паролем.")


def deadline_label(task):
    days = (date.fromisoformat(task["due_date"]) - date.today()).days
    if task["status"] == "Выполнена":
        return "Выполнена"
    if days < 0:
        return f"Просрочена · {abs(days)} дн."
    if days == 0:
        return "Сегодня"
    if days == 1:
        return "Завтра"
    return f"Через {days} дн."


def task_form(subjects, student_id, task=None):
    # Ключ формы включает студента и задачу, чтобы поля разных записей не смешивались.
    editing = task is not None
    current = task or {}
    subject_ids = list(subjects)
    form_id = current["id"] if editing else f"new_{st.session_state.get('created_count', 0)}"
    with st.form(f"form_{student_id}_{form_id}"):
        title = st.text_input("Название", value=current.get("title", ""), max_chars=160)
        description = st.text_area("Описание", value=current.get("description", ""), max_chars=3000)
        left, right = st.columns(2)
        subject = left.selectbox("Дисциплина", subject_ids, format_func=subjects.get,
                                 index=subject_ids.index(current.get("subject_id", subject_ids[0])))
        initial_due = date.fromisoformat(current["due_date"]) if editing else date.today() + timedelta(days=1)
        # Виджет Streamlit читает год из четырёх цифр на всех платформах.
        # Старые записи с более ранним годом по-прежнему доступны в форме.
        earliest_picker_date = date(1000, 1, 1)
        legacy_due = initial_due < earliest_picker_date
        if legacy_due:
            due = right.text_input("Срок сдачи (ГГГГ-ММ-ДД)", value=initial_due.isoformat())
        else:
            due = right.date_input("Срок сдачи", value=initial_due, format="DD.MM.YYYY",
                                   min_value=earliest_picker_date, max_value=date.max)
        priority = left.selectbox("Приоритет", PRIORITIES,
                                  index=PRIORITIES.index(current.get("priority", "Средний")))
        status = right.selectbox("Статус", STATUSES,
                                 index=STATUSES.index(current.get("status", STATUSES[0])))
        submitted = st.form_submit_button("Сохранить изменения" if editing else "Создать задачу",
                                          type="primary")
    if submitted:
        if legacy_due:
            try:
                due = date.fromisoformat(due)
            except ValueError:
                st.error("Введите существующую дату в формате ГГГГ-ММ-ДД.")
                return
        if not title.strip() or due is None:
            st.error("Введите название задачи и выберите срок сдачи.")
            return
        values = dict(title=title.strip(), description=description, subject_id=subject,
                      student_id=student_id, due_date=due.isoformat(), priority=priority, status=status)
        if editing:
            changes = {key: value for key, value in values.items() if value != task[key]}
            if changes:
                api("PATCH", f"/tasks/{task['id']}", json=changes)
            saved(f"Изменения задачи №{task['id']} сохранены.")
        else:
            created = api("POST", "/tasks", json=values)
            st.session_state["created_count"] = st.session_state.get("created_count", 0) + 1
            saved(f"Создана задача №{created['id']}.")


def main():
    css = Path(__file__).with_name("planner.css").read_text(encoding="utf-8")
    st.html(f"<style>{css}</style>")
    if "notice" in st.session_state:
        st.success(st.session_state.pop("notice"))
    account = st.session_state.get("account")
    if not account:
        st.title("Учебный планировщик")
        st.subheader("Вход в личный план", anchor="login")
        with st.form("login", clear_on_submit=True):
            username = st.text_input("Логин", max_chars=64)
            password = st.text_input("Пароль", type="password", max_chars=128)
            if st.form_submit_button("Войти", type="primary"):
                if username.strip() and password:
                    signed_in = api("POST", "/auth/login", form_error=True, json={
                        "username": username.strip(), "password": password,
                    })
                    if signed_in:
                        st.session_state["account"] = signed_in
                        st.rerun()
                else:
                    st.error("Введите логин и пароль.")
        month_calendar(date.today())
        return
    pages = {"dashboard":"Главная", "schedule":"Расписание", "tasks":"Задачи", "progress":"Прогресс",
             "analytics":"Аналитика", "subjects":"Дисциплины", "profile":"Профиль", "settings":"Настройки"}
    if account.get("role") == "Admin":
        pages["admin"] = "Администрирование"
    current = st.query_params.get("page", "dashboard")
    if current not in pages:
        st.error("Раздел недоступен.")
        return
    def navigate():
        st.query_params["page"] = st.session_state.section
    st.radio("Навигация", list(pages), format_func=pages.get, index=list(pages).index(current), horizontal=True,
                         key="section", on_change=navigate, label_visibility="collapsed")
    if current == "profile":
        profile(account)
        st.text(account["student"]["name"])
        st.button("Выйти", on_click=st.session_state.clear)
        return
    if current == "settings":
        st.subheader("Настройки")
        st.selectbox("Период аналитики", ["День", "Неделя", "Месяц"],
                     index=["День", "Неделя", "Месяц"].index(st.session_state.get("preferred_period","День")),
                     key="period_setting", on_change=save_period)
        st.caption("Применяется к странице аналитики в текущем сеансе.")
        return
    subjects = {row["id"]: row["name"] for row in api("GET", "/subjects")}
    if current == "subjects":
        disciplines(subjects)
        return
    if current == "admin":
        administration(subjects)
        return
    if current == "analytics":
        statistics()
        return
    all_tasks = api("GET", "/tasks")
    if current == "tasks":
        task_page(subjects, account["student"]["id"], all_tasks)
    elif current == "schedule":
        weekly_agenda(all_tasks, subjects, date.today())
        month_calendar(date.today())
    elif current == "progress":
        subject_progress(all_tasks, subjects)
    else:
        st.title("Обзор учебного плана")
        pending = [t for t in all_tasks if t["status"] != "Выполнена"]
        late = [t for t in pending if t["due_date"] < date.today().isoformat()]
        dashboard(all_tasks, pending, late, subjects)


def save_period():
    st.session_state.preferred_period = st.session_state.period_setting


def dashboard(all_tasks, pending, late, subjects):
    a, b, c = st.columns(3)
    a.metric("Открытые задачи", len(pending), border=True)
    b.metric("Просрочены", len(late), border=True)
    c.metric("Выполнены", len(all_tasks) - len(pending), border=True)
    suggested = api("GET", "/recommendation")
    with st.container(border=True):
        st.subheader("Что делать первым?")
        if suggested:
            st.text(suggested["title"])
            st.caption(f"{subjects[suggested['subject_id']]} · {deadline_label(suggested)} · приоритет: {suggested['priority']}.")
            st.caption("Рекомендация учитывает близость срока (60%) и приоритет (40%).")
        else:
            st.caption("Все задачи выполнены или план пока пуст.")

    def open_section(section):
        st.session_state.section = section
        st.query_params["page"] = section

    for column, (section, label) in zip(st.columns(3), (
        ("tasks", "Открыть задачи"), ("schedule", "Смотреть расписание"),
        ("analytics", "Посмотреть аналитику"),
    )):
        column.button(label, on_click=open_section, args=(section,))


def task_page(subjects, student, all_tasks):
    st.subheader("Мои задачи", anchor="tasks")
    with st.expander("Фильтры задач"):
        left, right = st.columns(2)
        subject = left.selectbox("Дисциплина", [None, *subjects], format_func=lambda key: subjects.get(key, "Все дисциплины"))
        status = right.selectbox("Статус", [None, *STATUSES], format_func=lambda value: value or "Все статусы")
        start = left.date_input("Срок с", value=None, format="DD.MM.YYYY")
        end = right.date_input("Срок по", value=None, format="DD.MM.YYYY")
    search = st_keyup("Поиск по названию", placeholder="Введите часть названия", debounce=250, key="search_title") or ""
    if start and end and start > end:
        st.warning("Начало периода должно быть раньше конца или совпадать с ним.")
        tasks = []
    else:
        params = dict(student_id=student, subject_id=subject, status=status,
                      search=search.strip() or None, due_from=start, due_to=end)
        tasks = api("GET", "/tasks", params=params)
    if tasks:
        st.dataframe([{
            "№": t["id"], "Задача": t["title"], "Дисциплина": subjects[t["subject_id"]],
            "Срок": date.fromisoformat(t["due_date"]), "Приоритет": t["priority"],
            "Статус": t["status"], "До срока": deadline_label(t),
        } for t in tasks], hide_index=True, width="stretch",
            column_config={"Срок": st.column_config.DateColumn(format="DD.MM.YYYY")})
    else:
        st.info("Задач по выбранным условиям нет. Измените фильтры или добавьте задачу.")

    with st.expander("Добавить задачу", expanded=not all_tasks):
        if subjects:
            task_form(subjects, student)
        else:
            st.info("Сначала добавьте дисциплину ниже.")
    if tasks:
        st.subheader("Действия с задачей")
        by_id = {t["id"]: t for t in tasks}
        choice_key = f"choice_{student}"
        # Порядок строк может измениться после PATCH. Восстанавливаем выбор по ID.
        selection = st.session_state.get(f"selected_{student}")
        options = sorted(by_id)
        task_id = st.selectbox("Выберите задачу", options, key=choice_key,
                               index=options.index(selection) if selection in by_id else 0,
                               format_func=lambda key: f"№{key} · {by_id[key]['title']}")
        st.session_state[f"selected_{student}"] = task_id
        task = by_id[task_id]
        if task["description"]:
            st.text(task["description"])
        if task["status"] != "Выполнена" and st.button("Отметить выполнение"):
            api("PATCH", f"/tasks/{task_id}", json={"status": "Выполнена"})
            saved(f"Задача №{task_id} выполнена.")
        with st.expander("Редактировать задачу"):
            task_form(subjects, student, task)
        with st.expander("Удалить задачу"):
            confirm = st.checkbox(f"Подтверждаю удаление задачи №{task_id}",
                                  key=f"confirm_{student}_{task_id}")
            if st.button("Удалить окончательно", disabled=not confirm):
                api("DELETE", f"/tasks/{task_id}")
                saved(f"Задача №{task_id} удалена.")



def disciplines(subjects):
    st.subheader("Дисциплины", anchor="subjects")
    st.text(" · ".join(subjects.values()))
    with st.form("subject_add", clear_on_submit=True):
        name = st.text_input("Название новой дисциплины", max_chars=100)
        if st.form_submit_button("Добавить в общий справочник"):
            if not name.strip():
                st.error("Введите название дисциплины.")
            elif api("POST", "/subjects", json={"name": name.strip()}, form_error=True):
                saved("Дисциплина добавлена. Теперь её можно выбрать для задачи.")

def statistics():
    import pandas as pd
    st.title("Статистика и аналитика")
    period = st.radio("Период", ["День", "Неделя", "Месяц"], horizontal=True,
                      index=["День", "Неделя", "Месяц"].index(st.session_state.get("preferred_period", "День")))
    data = api("GET", "/analytics", params={"period":{"День":"day","Неделя":"week","Месяц":"month"}[period]})
    columns = st.columns(4)
    for column, (label, key) in zip(columns, [("Всего","total"),("Выполнено","done"),("Открыто","pending"),("Просрочено","overdue")]):
        column.metric(label, data[key])
    st.metric("Индивидуальный прогресс", f"{data['percent']} %")
    statuses = pd.DataFrame({"Статус":["Выполнено","Открыто"], "Задач":[data["done"],data["pending"]]})
    st.subheader("Распределение задач")
    if data["total"]:
        st.vega_lite_chart(statuses, {"mark":{"type":"arc","innerRadius":50}, "encoding":{
            "theta":{"field":"Задач","type":"quantitative"},"color":{"field":"Статус","type":"nominal",
            "scale":{"range":["#36578b","#acbdd7"]}},"tooltip":[{"field":"Статус"},{"field":"Задач"}]}})
    else:
        st.info("Пока нет задач.")
    series = pd.DataFrame(data["series"]).set_index("period")
    st.subheader("Доля выполненных задач, %")
    st.line_chart(series["percent"], color="#36578b")
    st.subheader("Активность по периодам")
    st.bar_chart(series["activity"], color="#597aac")
    st.subheader("Завершения за период")
    st.bar_chart(series["completions"], color="#665793")
    st.subheader("Выполненные и открытые")
    st.bar_chart(statuses.set_index("Статус"), color="#587295")


def administration(subjects):
    st.title("Администрирование")
    data = api("GET", "/admin/overview")
    st.caption(f"Пользователи: {len(data['users'])} · Задачи: {data['tasks']} · Дисциплины: {data['subjects']}")
    st.dataframe(data["users"], hide_index=True)
    users = {u["id"]:u["name"] for u in data["users"]}
    selected = st.selectbox("Пользователь", list(users), format_func=users.get)
    with st.form(f"rename_{selected}"):
        name = st.text_input("Имя пользователя", value=users[selected], max_chars=100)
        if st.form_submit_button("Сохранить имя пользователя"):
            if api("PATCH", f"/admin/users/{selected}", json={"name":name}, form_error=True):
                saved("Имя обновлено.")
    disciplines(subjects)
    if subjects:
        subject = st.selectbox("Редактировать дисциплину", list(subjects), format_func=subjects.get)
        with st.form(f"edit_subject_{subject}"):
            name = st.text_input("Новое название", value=subjects[subject], max_chars=100)
            if st.form_submit_button("Переименовать"):
                if api("PATCH", f"/admin/subjects/{subject}", json={"name":name}, form_error=True):
                    saved("Название обновлено.")
        confirm = st.checkbox("Подтверждаю удаление дисциплины", key=f"remove_{subject}")
        if st.button("Удалить дисциплину", disabled=not confirm):
            if api("DELETE", f"/admin/subjects/{subject}", form_error=True):
                saved("Дисциплина удалена.")
    st.subheader("Последние операции и ошибки")
    st.dataframe(data["events"], hide_index=True)


try:
    main()
finally:
    st.html('<footer class="planner-footer">Made by Arailym</footer>')
