# AI App (FastAPI backend + admin)

FastAPI/SQLAlchemy backend с JWT-авторизацией, ролями/permissions, админкой, Celery и Redis. Nginx проксирует фронт и API.

**Дефолтный админ:** `email=admin@gmail.com`, `password=admin` (создаётся при первом запуске/сидировании БД).

## Стек
- Python 3.11, FastAPI, SQLAlchemy, Alembic
- PostgreSQL, Redis
- Celery
- Nginx (reverse proxy для фронта и API)
- Pytest

## Клонирование
```bash
git clone https://gitlab.com/trase100/ai-app.git ai-app
cd ai-app
```

## Быстрый старт (Docker Compose)
1) Скопируйте переменные окружения:
```bash
cp backend/.env.example backend/.env  # при отсутствии — создайте файл вручную
```
2) Запустите:
```bash
docker compose up -d --build
```
3) API: http://localhost:8000, Swagger: http://localhost:8000/docs  
   Фронт (если собран `frontend/dist`): http://localhost

## Переменные окружения (backend/.env)
Обязательные:
- `SQLALCHEMY_DATABASE_URI=postgresql+psycopg2://USER:PASS@db:5432/DBNAME`
- `SECRET_KEY=...` (JWT)
- `API_KEY`, `BASE_URL` (если нужен внешний AI)

Опциональные:
- `SQLALCHEMY_TEST_DATABASE_URI` — база для тестов
- `REDIS_HOST`/`REDIS_PORT`/`REDIS_DB`
- `CELERY_BROKER_URL`/`CELERY_RESULT_BACKEND`
- `GOOGLE_CLIENT_ID`/`GOOGLE_CLIENT_SECRET` (OAuth)
- `FRONTEND_URL` (CORS)

## Локальная разработка без Docker
```bash
cd backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env  # или создайте .env
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

## Миграции
```bash
cd backend
alembic upgrade head
```

## Тесты
```bash
cd backend
pytest
```

## CI/CD (build/test/deploy)
- Build (docker): `docker compose build`
- Test (локально): `cd backend && pytest`
- Deploy (compose): `docker compose up -d --build` (или ваш пайплайн CI/CD)

## Данные и схема
- Начальные данные: `db/data.sql`
- Схема БД: `db/schema.sql`

## Что умеет
- JWT-аутентификация, роли и permissions (админка через API).
- Работа с резюме/вакансиями, транзакции токенов, логи.
- Redis для кеша/сессий, Celery для фоновых задач.
- Nginx в роли reverse proxy (фронт + API).

## Структура (ключевые директории)
- `backend/` — FastAPI, alembic, celery.
- `backend/routes/` — пользовательские ручки.
- `backend/admin/` — админские ручки и модели.
- `backend/models/` — SQLAlchemy-модели.
- `backend/services/` — бизнес-логика, Redis и т.п.
- `db/` — схема и сиды (`schema.sql`, `data.sql`).
- `frontend/dist/` — собранный фронт (опционально).

## Авторизация и дефолты
- Админ по умолчанию: `email=admin@gmail.com`, `password=admin`.

## Полезные ссылки
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`
- Админ API: `http://localhost:8000/api/admin/...`
