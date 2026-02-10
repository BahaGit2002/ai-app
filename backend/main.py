import logging
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from sqlite3 import DatabaseError, IntegrityError
from urllib.request import Request

from starlette.middleware.sessions import SessionMiddleware
from starlette.responses import JSONResponse

from core.config import Config
from core.logging_config import setup_logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from db.database import SessionLocal
from db.init import init_roles, init_users, load_bundles_with_schemas
from celery_app import sync_redis_with_db_task
from middleware.token_middleware import TokenUpdateMiddleware
from routes.auth import router as auth_router
from routes.resumes import router as resumes_router
from routes.utils import router as utils_router
from admin.routes import router as admin_router
from routes.settings import router as settings_router
from routes.users import router as users_router
from routes.vacancies import router as vacancies_router
from routes.matching import router as matching_router
from routes.layout import router as layout_router

from services.endpoint_discovery import EndpointDiscovery
from services.settings import initialize_settings

setup_logging()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    with SessionLocal() as db:
        initialize_settings(db)
        logger.info("Application settings initialized during startup")
        EndpointDiscovery.initialize_endpoints_in_db(app, db)
        logger.info("Scanning application endpoints.")
        init_roles(
            [users_router, settings_router, admin_router, utils_router,
             auth_router, resumes_router, vacancies_router,
             matching_router, layout_router]
        )
        logger.info("init roles.")
        sync_redis_with_db_task.delay()
        init_users(db)
        load_bundles_with_schemas(db)
    app.state.thread_pool = ThreadPoolExecutor(max_workers=40)
    yield
    app.state.thread_pool.shutdown()

app = FastAPI(
    title=Config.APP_NAME,
    description=Config.APP_DESCRIPTION,
    version="1.0.0",
    lifespan=lifespan,
)


# Middleware/Error handling скрытие на время разработки
@app.middleware("http")
async def error_handling_middleware(request: Request, call_next):
    try:
        response = await call_next(request)
        return response
    except (IntegrityError, DatabaseError) as e:
        logger.error(f"Database error: {str(e)}")
        return JSONResponse(
            status_code=400,
            content={
                "detail": "Ошибка валидации данных. Проверь введённые значения."
            }
        )
    except Exception as e:
        error_text = str(e)
        if "Insufficient balance" in error_text:
            return JSONResponse(
                status_code=402, content={
                    "detail": "Insufficient balance to run this request."
                }
            )
        logger.error(f"Unexpected error: {str(e)}")
        return JSONResponse(
            status_code=500,
            content={
                "detail": "Внутренняя ошибка сервера. Обратитесь к администратору."
            }
        )


app.add_middleware(
    SessionMiddleware,
    secret_key=Config.SECRET_KEY,
    session_cookie="session",
    max_age=Config.ACCESS_TOKEN_TIME * 60 * 60,
    same_site="lax",
    https_only=False  # Для production - True
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(TokenUpdateMiddleware)

app.include_router(auth_router)
app.include_router(settings_router)
app.include_router(resumes_router)
app.include_router(utils_router)
app.include_router(admin_router)
app.include_router(users_router)
app.include_router(vacancies_router)
app.include_router(matching_router)
app.include_router(layout_router)
