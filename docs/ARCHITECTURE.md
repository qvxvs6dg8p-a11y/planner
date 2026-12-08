# Архитектура учебного планировщика

## Архитектура системы
```mermaid
flowchart LR
 Student[Студент] --> Web[Streamlit]
 Admin[Администратор] --> Web
 Web -->|HTTP JSON Bearer| API[FastAPI]
 Android[Android AccountActivity] -->|HTTP через adb reverse| API
 API --> ORM[SQLModel и SQLAlchemy] --> DB[(SQLite в режиме WAL)]
 Offline[Android MainActivity] --> Planner --> SqliteTasks --> Local[(Локальная SQLite)]
```

## Компоненты и зависимости
```mermaid
flowchart TD
 UI[ui.py] --> Forms[Формы и маршрутизация страниц]
 Forms --> REST[routers.auth / tasks / management]
 REST --> Auth[current_student и require_admin]
 REST --> Model[Student / Subject / Task / Activity]
 Auth --> Accounts[StudentAccount / Administrator]
 Model --> Session[Сессия на запрос]
 Accounts --> Session
```

| Компонент | Два возможных сбоя | Обнаружение |
|---|---|---|
| Интерфейс | Недоступный сервер, неверная форма | Сообщение на странице, тест формы |
| REST API | Некорректный JSON, неизвестный ID | Ответы 422 и 404 |
| Авторизация | Истёкший токен, чужая роль | Ответы 401 и 403 |
| База | Нарушение ссылки, сбой транзакции | Проверка целостности, rollback |
| Android | Потеря соединения, пустая выдача | Экран ошибки и сообщение списка |

## Последовательность обновления
```mermaid
sequenceDiagram
 actor User as Студент
 participant UI as Streamlit / Android
 participant API as FastAPI
 participant DB as SQLite
 User->>UI: Сохранить изменения
 UI->>API: PATCH /tasks/{id}, Bearer
 API->>DB: Проверка аккаунта и владельца
 API->>DB: Обновление задачи и запись события
 DB-->>API: COMMIT
 API-->>UI: 200 и сохранённые поля
 UI->>API: Читать обновлённый план
```
