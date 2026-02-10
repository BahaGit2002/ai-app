import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy_utils import create_database, drop_database, database_exists
from fastapi.testclient import TestClient
from core.config import Config
from db.database import Base, get_db
from main import app

TEST_DATABASE_URL = Config.SQLALCHEMY_TEST_DATABASE_URI
POSTGRES_ADMIN_URL = Config.SQLALCHEMY_TEST_DATABASE_URI.replace("test_db", "postgres")


@pytest.fixture(scope="session")
def engine():
    """Main DB for tests."""
    admin_engine = create_engine(POSTGRES_ADMIN_URL)
    with admin_engine.connect() as conn:
        conn.execute(text("ALTER DATABASE template1 REFRESH COLLATION VERSION;"))
        conn.execute(text("ALTER DATABASE postgres REFRESH COLLATION VERSION;"))
        conn.commit()

    if not database_exists(TEST_DATABASE_URL):
        create_database(TEST_DATABASE_URL, template="template0")

    engine_ = create_engine(TEST_DATABASE_URL)
    Base.metadata.create_all(bind=engine_)
    yield engine_
    engine_.dispose()
    Base.metadata.drop_all(bind=engine_)
    with admin_engine.connect() as conn:
        conn.execute(text("SELECT pg_terminate_backend(pg_stat_activity.pid) "
                          "FROM pg_stat_activity "
                          "WHERE pg_stat_activity.datname = 'test_db' AND pid <> pg_backend_pid();"))
        conn.commit()
    drop_database(TEST_DATABASE_URL)


@pytest.fixture(scope="function")
def db_session(engine):
    """DB session for each test."""
    connection = engine.connect()
    transaction = connection.begin()
    session_local = sessionmaker(autocommit=False, autoflush=False, bind=connection)
    db = session_local()
    try:
        yield db
    finally:
        db.close()
        transaction.rollback()
        connection.close()


@pytest.fixture(scope="function")
def client(db_session):
    """TestClient with overridden get_db."""

    def override_get_db():
        try:
            yield db_session
        finally:
            db_session.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
