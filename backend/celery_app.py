import threading
import time
from celery import Celery
from core.config import Config
from db.database import SessionLocal
from services.redis_cache_service import cache_service

celery = Celery(
    "ai_app",
    broker=Config.CELERY_BROKER_URL,
    backend=Config.CELERY_RESULT_BACKEND
)


@celery.task
def sync_redis_with_db_task():
    with SessionLocal() as db:
        cache_service.sync_redis_with_db(db)


@celery.task
def push_new_token_task(user_id: int, access_token: str, refresh_token: str):
    cache_service.set_pending_token(user_id, access_token, refresh_token)


def start_periodic_task():
    def loop():
        while True:
            print("⏰ Запуск периодической задачи sync_redis_with_db_task()")
            sync_redis_with_db_task.delay()
            time.sleep(3600)

    t = threading.Thread(target=loop, daemon=True)
    t.start()


start_periodic_task()
