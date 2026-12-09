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
    selected = st.session_state.get("schedule_day", today)
    monday = selected - timedelta(days=selected.weekday())
    by_day = {}
    for task in tasks:
        by_day.setdefault(task["due_date"], []).append(task)

    def select_day(day):
        st.session_state.schedule_day = day

    with st.container(horizontal=True):
        st.button("← Неделя", on_click=select_day, args=(selected - timedelta(days=7),))
        st.button("К сегодняшнему дню", on_click=select_day, args=(today,))
        st.button("Неделя →", on_click=select_day, args=(selected + timedelta(days=7),))
    sunday = monday + timedelta(days=6)
    st.caption(f"{monday:%d.%m.%Y} — {sunday:%d.%m.%Y}")
    with st.container(horizontal=True):
        for offset, weekday in enumerate(WEEKDAYS):
            day = monday + timedelta(days=offset)
            st.button(f"{weekday} {day:%d.%m}", key=f"week_{day}", on_click=select_day,
                      args=(day,), type="primary" if day == selected else "secondary")

    st.subheader(f"{DAYS[selected.weekday()]} · {selected:%d.%m.%Y}")
    entries = by_day.get(selected.isoformat(), [])
    if entries:
        for task in entries:
            task_row(task, subjects)
    else:
        st.caption("На этот день сдач нет.")

    with st.container(key="schedule-month", border=True):
        st.subheader(f"{MONTHS[selected.month - 1]} {selected.year}")
        first = selected.replace(day=1)
        last = selected.replace(day=calendar.monthrange(selected.year, selected.month)[1])
        with st.container(horizontal=True):
            st.button("← Месяц", on_click=select_day, args=((first - timedelta(days=1)).replace(day=1),))
            st.button("Месяц →", on_click=select_day, args=(last + timedelta(days=1),))
        for col, weekday in zip(st.columns(7), WEEKDAYS):
            col.caption(weekday)
        for week in calendar.monthcalendar(selected.year, selected.month):
            for col, number in zip(st.columns(7), week):
                if number:
                    day = selected.replace(day=number)
                    count = len(by_day.get(day.isoformat(), []))
                    col.button(f"{number} ·" if count else str(number), key=f"month_{day}",
                               help=f"{day:%d.%m.%Y} · задач: {count}", width="stretch",
                               type="primary" if day == selected else "secondary",
                               on_click=select_day, args=(day,))
        st.caption("Точкой отмечены дни с задачами.")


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
        elif code == 400 and path in ("/auth/password", "/auth/register"):
            st.error(error.response.json()["detail"])
        else:
            st.error(f"Сервер вернул ошибку {code}. Попробуйте ещё раз.")
        if form_error:
            return None
        st.stop()
    except requests.RequestException:
        st.error("Не удалось связаться с сервером. Проверьте, запущен ли FastAPI.")
        if form_error:
            return None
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
        subject_options = subject_ids if editing else [*subject_ids, None]
        subject = left.selectbox("Дисциплина", subject_options, format_func=lambda key: subjects.get(key, "＋ Новая дисциплина"),
                                 index=subject_options.index(current.get("subject_id", subject_options[0])))
        if not editing:
            new_subject = left.text_input("Название новой дисциплины", max_chars=100, help="Заполните, если выбрали «Новая дисциплина».")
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
        if subject is None:
            if not new_subject.strip():
                st.error("Введите название новой дисциплины.")
                return
            subject = next((key for key, name in subjects.items() if name.casefold() == new_subject.strip().casefold()), None)
            if subject is None:
                created_subject = api("POST", "/subjects", json={"name": new_subject.strip()}, form_error=True)
                if not created_subject:
                    return
                subject = created_subject["id"]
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
            open_page("tasks")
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
        with st.expander("Регистрация"):
            with st.form("register", clear_on_submit=True):
                display_name = st.text_input("Имя студента", max_chars=100)
                new_login = st.text_input("Логин для регистрации", max_chars=64)
                secret = st.text_input("Пароль для регистрации", type="password", max_chars=128)
                if st.form_submit_button("Создать аккаунт"):
                    if not display_name.strip() or not new_login.strip() or len(secret) < 12:
                        st.error("Введите имя, логин и пароль длиной от 12 символов.")
                    elif api("POST", "/auth/register", form_error=True, json={
                        "name": display_name.strip(), "username": new_login.strip(), "password": secret,
                    }):
                        saved("Аккаунт создан. Войдите с новым логином.")
        month_calendar(date.today())
        return
    pages = {"dashboard":"Сегодня", "tasks":"Задачи", "schedule":"Расписание", "progress":"Прогресс",
             "analytics":"Аналитика", "subjects":"Дисциплины", "profile":"Профиль", "settings":"Настройки"}
    if account.get("role") == "Admin":
        pages["admin"] = "Администрирование"
    current = st.query_params.get("page", "dashboard")
    st.html('<div class="planner-wordmark">MyPlan</div>')
    with st.container(key="planner-menu", horizontal=True, gap="small"):
        for route in ("dashboard", "tasks", "schedule", "analytics"):
            active = route == {"progress": "analytics", "new": "tasks", "detail": "tasks"}.get(current, current)
            st.button(pages[route], key=f"nav_{route}", type="primary" if active else "secondary",
                      on_click=open_page, args=(route,))
        with st.popover(account["student"]["name"], icon=":material/account_circle:"):
            for route in ("profile", "subjects", "settings", "admin"):
                if route in pages:
                    st.button(pages[route], key=f"nav_{route}", on_click=open_page, args=(route,))
            st.button("Выйти", on_click=sign_out)
    if current not in pages and current not in ("detail", "new"):
        st.error("Раздел недоступен. Выбери страницу в меню.")
        return
    if current == "profile":
        profile(account)
        st.text(account["student"]["name"])
        return
    if current == "settings":
        st.subheader("Настройки")
        st.selectbox("Период аналитики", ["День", "Неделя", "Месяц"],
                     index=["День", "Неделя", "Месяц"].index(st.session_state.get("preferred_period","День")),
                     key="period_setting", on_change=save_period)
        st.caption("Применяется к странице аналитики в текущем сеансе.")
        return
    subjects = {row["id"]: row["name"] for row in api("GET", "/subjects")}
    if current in ("new", "detail"):
        st.button("К задачам", on_click=open_page, args=("tasks",))
        if current == "new":
            st.title("Новая задача")
            task_form(subjects, account["student"]["id"])
        else:
            task_id = st.query_params.get("id", "")
            if not task_id.isascii() or not task_id.isdecimal():
                st.error("Выберите задачу из списка.")
                return
            task = api("GET", f"/tasks/{task_id}")
            st.title(task["title"])
            task_form(subjects, account["student"]["id"], task)
            with st.expander("Удалить задачу"):
                confirm = st.checkbox(f"Подтверждаю удаление задачи №{task_id}")
                if st.button("Удалить окончательно", disabled=not confirm):
                    api("DELETE", f"/tasks/{task_id}")
                    open_page("tasks")
                    saved("Задача удалена.")
        return
    if current == "subjects":
        disciplines(subjects)
        return
    if current == "admin":
        administration(subjects)
        return
    if current == "analytics":
        st.button("Прогресс по дисциплинам", on_click=open_page, args=("progress",))
        statistics()
        return
    if current == "tasks":
        task_page(subjects, account["student"]["id"])
        return
    all_tasks = api("GET", "/tasks", params={"student_id": account["student"]["id"]})
    if current == "schedule":
        weekly_agenda(all_tasks, subjects, date.today())
    elif current == "progress":
        subject_progress(all_tasks, subjects)
    else:
        pending = [t for t in all_tasks if t["status"] != "Выполнена"]
        late = [t for t in pending if t["due_date"] < date.today().isoformat()]
        with st.container(key="planner-dashboard"):
            dashboard(all_tasks, pending, late, subjects)


def open_page(route):
    if "id" in st.query_params:
        del st.query_params["id"]
    st.query_params["page"] = route


def sign_out():
    st.query_params.clear()
    st.session_state.clear()


def save_period():
    st.session_state.preferred_period = st.session_state.period_setting


def dashboard(all_tasks, pending, late, subjects):
    today = date.today()
    completed = len(all_tasks) - len(pending)
    progress = round(100 * completed / len(all_tasks)) if all_tasks else 0
    st.html(f"""
        <section class="planner-hero" aria-labelledby="planner-home-title">
          <div class="planner-hero-intro">
            <p>{DAYS[today.weekday()]} · {today:%d.%m.%Y}</p>
            <h1 id="planner-home-title">Сегодня</h1>

          </div>
          <div class="planner-hero-progress">
            <div class="planner-progress-ring" style="--progress: {progress}%" aria-hidden="true">
              <strong>{progress}%</strong>
            </div>
            <div>
              <h2>Общий прогресс</h2>
              <p>Выполнено {completed} из {len(all_tasks)} задач</p>
            </div>
          </div>
        </section>""")
    st.button("Добавить задачу", type="primary", on_click=open_page, args=("new",))
    end = today + timedelta(days=6 - today.weekday())
    groups = [
        ("Просрочено", late),
        ("На сегодня", [t for t in pending if t["due_date"] == today.isoformat()]),
        ("На этой неделе", [t for t in pending if today.isoformat() < t["due_date"] <= end.isoformat()]),
    ]
    for label, tasks in groups:
        st.subheader(label)
        if not tasks:
            st.caption("Нет задач")
        for task in tasks:
            task_row(task, subjects)
    with st.expander("Что делать первым?"):
        suggested = api("GET", "/recommendation")
        st.text(suggested["title"] if suggested else "Все задачи выполнены.")
        st.caption("Учитываются срок и приоритет.")


def show_task(task_id):
    open_page("detail")
    st.query_params["id"] = str(task_id)


def task_row(task, subjects):
    task_id = task["id"]
    with st.container(border=True):
        st.button(task["title"], key=f"open_{task_id}", type="tertiary",
                  on_click=show_task, args=(task_id,))
        due = date.fromisoformat(task["due_date"])
        st.caption(f"{subjects[task['subject_id']]} · {due:%d.%m.%Y} · {task['status']} · {task['priority']}")
        if task["status"] != "Выполнена":
            with st.container(horizontal=True):
                if st.button("Готово", key=f"done_{task_id}", icon=":material/check:"):
                    api("PATCH", f"/tasks/{task_id}", json={"status":"Выполнена"})
                    saved("Задача выполнена.")
                if due < date.today() and st.button("На завтра", key=f"move_{task_id}"):
                    tomorrow = date.today() + timedelta(days=1)
                    api("PATCH", f"/tasks/{task_id}", json={"due_date":tomorrow.isoformat()})
                    saved(f"Новый срок — {tomorrow:%d.%m.%Y}.")


def task_page(subjects, student):
    st.subheader("Мои задачи", anchor="tasks")
    st.button("Добавить задачу", type="primary", on_click=open_page, args=("new",))
    search = st_keyup("Поиск по названию", placeholder="Введите часть названия", debounce=250, key="search_title") or ""
    with st.expander("Фильтры задач"):
        left, right = st.columns(2)
        subject = left.selectbox("Дисциплина", [None, *subjects], format_func=lambda key: subjects.get(key, "Все дисциплины"))
        status = right.selectbox("Статус", [None, *STATUSES], format_func=lambda value: value or "Все статусы")
        start = left.date_input("Срок с", value=None, format="DD.MM.YYYY")
        end = right.date_input("Срок по", value=None, format="DD.MM.YYYY")
        sort = left.selectbox("Сортировать задачи", ["По сроку", "По названию", "По приоритету"])
        direction = right.selectbox("Порядок", ["По возрастанию", "По убыванию"])
    if start and end and start > end:
        st.warning("Начало периода должно быть раньше конца или совпадать с ним.")
        tasks = []
    else:
        params = dict(student_id=student, subject_id=subject, status=status,
                      search=search.strip() or None, due_from=start, due_to=end,
                      sort={"По сроку":"due_date","По названию":"title","По приоритету":"priority"}[sort],
                      descending=direction == "По убыванию")
        tasks = api("GET", "/tasks", params=params)
    if not tasks:
        st.info("Задач по выбранным условиям нет. Измените фильтры или добавьте задачу.")
        return
    for task in tasks:
        task_row(task, subjects)
    with st.expander("Таблица задач"):
        st.dataframe([{
            "№": t["id"], "Задача": t["title"], "Дисциплина": subjects[t["subject_id"]],
            "Срок": date.fromisoformat(t["due_date"]), "Приоритет": t["priority"],
            "Статус": t["status"], "До срока": deadline_label(t),
        } for t in tasks], hide_index=True, width="stretch",
            column_config={"Срок": st.column_config.DateColumn(format="DD.MM.YYYY")})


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
            "scale":{"domain":["Выполнено","Открыто"],"range":["#3b5848","#b8c6b5"]}},
            "tooltip":[{"field":"Статус"},{"field":"Задач"}]}})
    else:
        st.info("Пока нет задач.")
    series = pd.DataFrame(data["series"]).set_index("period")
    periods = list(series.index)
    if len(periods) > 1:
        first, last = st.select_slider("Интервал истории", options=periods, value=(periods[0], periods[-1]),
                                       key=f"history_interval_{period}")
        series = series.loc[first:last]
    st.subheader("Доля выполненных задач, %")
    st.line_chart(series["percent"], color="#3b5848")
    st.subheader("Активность по периодам")
    st.bar_chart(series["activity"], color="#748d79")
    st.subheader("Завершения за период")
    st.bar_chart(series["completions"], color="#3b5848")
    st.subheader("Выполненные и открытые")
    st.bar_chart(statuses.set_index("Статус"), color="#748d79")
    st.subheader("Сравнение периодов")
    st.dataframe(series.rename(columns={"percent":"Выполнено, %","activity":"Действия","completions":"Завершения"})
                 .rename_axis("Начало периода"), width="stretch")


def administration(subjects):
    st.title("Администрирование")
    data = api("GET", "/admin/overview")
    st.caption(f"Пользователи: {len(data['users'])} · Задачи: {data['tasks']} · Дисциплины: {data['subjects']}")
    search = st.text_input("Поиск по имени или логину").strip().casefold()
    left, right = st.columns(2)
    role = left.selectbox("Роль пользователя", ["Все роли", "Admin", "User"])
    order = right.selectbox("Сортировать пользователей", ["По ID", "По имени", "По логину"])
    rows = [u for u in data["users"] if role in ("Все роли", u["role"])
            and (search in u["name"].casefold() or search in (u["login"] or "").casefold())]
    key = {"По ID":"id", "По имени":"name", "По логину":"login"}[order]
    rows.sort(key=lambda u: (u["id"] if key == "id" else (u[key] or "").casefold(), u["id"]))
    if rows:
        st.dataframe(rows, hide_index=True)
        users = {u["id"]:u["name"] for u in rows}
        selected = st.selectbox("Пользователь", list(users), format_func=users.get)
        with st.form(f"rename_{selected}"):
            name = st.text_input("Имя пользователя", value=users[selected], max_chars=100)
            if st.form_submit_button("Сохранить имя пользователя"):
                if api("PATCH", f"/admin/users/{selected}", json={"name":name}, form_error=True):
                    saved("Имя обновлено.")
    else:
        st.info("Пользователей по выбранным условиям нет.")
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
