from contextlib import asynccontextmanager
from asyncio import Semaphore
from importlib.resources import files
import secrets

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.exception_handlers import http_exception_handler
from starlette.exceptions import HTTPException
from sqlmodel import Session
from app.database.models import Activity
from app.routers.management import router as management

from app.database.db import engine
from app.routers.auth import router as auth_router
from app.routers.tasks import router
from seed import seed_demo


def create_app(bind=engine):
    @asynccontextmanager
    async def lifespan(app):
        app.state.database_slots = Semaphore(24)
        seed_demo(bind)
        yield

    api = FastAPI(title="Учебный планировщик", version="1.0", lifespan=lifespan,
                  docs_url=None, redoc_url=None)
    api.state.database = bind
    api.state.signing_key = secrets.token_bytes(32)
    api.include_router(auth_router)
    api.include_router(router)
    api.include_router(management)

    def record_error(request, status):
        route = request.scope.get("route")
        if route:
            with Session(bind) as log:
                log.add(Activity(student_id=getattr(request.state, "student_id", None),
                                 operation=request.method + " " + route.path, status=status))
                log.commit()

    @api.exception_handler(HTTPException)
    async def http_error(request, error):
        record_error(request, error.status_code)
        return await http_exception_handler(request, error)

    @api.exception_handler(Exception)
    async def server_error(request, error):
        record_error(request, 500)
        return JSONResponse({"detail":"Внутренняя ошибка сервера."}, status_code=500)
    api.mount("/swagger-assets", StaticFiles(directory=str(files("swagger_ui") / "static")), name="swagger")

    @api.get("/docs", include_in_schema=False)
    def swagger():
        return get_swagger_ui_html(
            openapi_url="/openapi.json", title="Планировщик · Swagger UI",
            swagger_js_url="/swagger-assets/swagger-ui-bundle.js",
            swagger_css_url="/swagger-assets/swagger-ui.css",
            swagger_favicon_url="/swagger-assets/favicon-32x32.png",
        )

    @api.get("/", tags=["Сервис"])
    def health():
        return {"status": "ok"}

    @api.exception_handler(RequestValidationError)
    async def validation_error(_request: Request, error: RequestValidationError):
        record_error(_request, 422)
        details = [
            {key: item[key] for key in ("loc", "msg", "type")}
            for item in error.errors()
        ]
        return JSONResponse({"detail": details}, status_code=422)

    return api


app = create_app()
