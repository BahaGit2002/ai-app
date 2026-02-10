import json
import os
from functools import lru_cache
from pathlib import Path
from typing import Dict, Any, Optional

import logging
from dotenv import load_dotenv

logger = logging.getLogger(__name__)


def setup_environment() -> bool:
    """Load environment variables from .env file."""
    env_path = Path(__file__).parent.parent / ".env"

    if not env_path.exists():
        logger.warning(".env file not found")
        return False

    load_dotenv(dotenv_path=env_path)
    return True


class FileLoaderMixin:
    """Mixin for loading text and JSON files from directories."""

    @classmethod
    def _load_files_from_directory(
        cls,
        relative_path: str,
        extension: str,
        processor: callable,
        key_transformer: Optional[callable] = None
    ) -> Dict[str, Any]:
        """
        Generic method to load files from directory.

        Args:
            relative_path: Relative path to directory
            extension: File extension to filter (e.g., '.txt', '.json')
            processor: Function to process file content
            key_transformer: Function to transform filename to dict key

        Returns:
            Dictionary with filename (without extension) as key and processed content as value
        """
        base_dir = Path(__file__).parent.parent
        absolute_path = base_dir / relative_path

        if not absolute_path.is_dir():
            raise FileNotFoundError(f"Directory not found: {absolute_path}")

        result = {}
        default_key_transformer = lambda f: f.replace(extension, "").upper()
        transform_key = key_transformer or default_key_transformer

        for file_path in absolute_path.glob(f"*{extension}"):
            try:
                key = transform_key(file_path.name)
                content = processor(file_path)
                result[key] = content
            except (IOError, json.JSONDecodeError, UnicodeDecodeError) as e:
                logger.warning(f"Failed to load {file_path}: {e}")
                continue

        return result

    @classmethod
    @lru_cache(maxsize=1)
    def load_text_files(cls, relative_path: str) -> Dict[str, str]:
        """Load all text files from directory."""

        def process_text_file(file_path: Path) -> str:
            return file_path.read_text(encoding="utf-8").strip()

        return cls._load_files_from_directory(
            relative_path=relative_path,
            extension=".txt",
            processor=process_text_file
        )

    @classmethod
    @lru_cache(maxsize=1)
    def load_json_files(cls, relative_path: str) -> Dict[str, Any]:
        """Load all JSON files from directory."""

        def process_json_file(file_path: Path) -> Any:
            return json.loads(file_path.read_text(encoding="utf-8"))

        return cls._load_files_from_directory(
            relative_path=relative_path,
            extension=".json",
            processor=process_json_file
        )


class Config(FileLoaderMixin):
    """Application configuration with lazy loading."""

    # Application description
    APP_DESCRIPTION: str = os.getenv("APP_DESCRIPTION", "Project description")

    # Token settings
    INITIAL_TOKENS: int = int(os.getenv('INITIAL_TOKENS', 150))

    # Resume settings
    MAX_RESUME_SIZE: int = int(os.getenv('MAX_RESUME_SIZE', 500))
    DEFAULT_RESUME_TITLE: str = os.getenv('DEFAULT_RESUME_TITLE', "Resume")
    DEFAULT_RESUME_CONTENT: str = os.getenv(
        'DEFAULT_RESUME_CONTENT', "Resume content"
    )

    # Application settings
    APP_NAME: str = os.getenv("APP_NAME", "Resume Generator")

    # Database settings
    POSTGRES_DB: str = os.getenv("POSTGRES_DB", "")
    POSTGRES_TEST_DB: str = os.getenv("POSTGRES_TEST_DB", "")
    POSTGRES_USER: str = os.getenv("POSTGRES_USER", "")
    POSTGRES_PASSWORD: str = os.getenv("POSTGRES_PASSWORD", "")
    POSTGRES_PORT: int = int(os.getenv("POSTGRES_PORT", 5432))
    POSTGRES_HOST: str = os.getenv("POSTGRES_HOST", "localhost")
    SQLALCHEMY_DATABASE_URI: str = os.getenv(
        "SQLALCHEMY_DATABASE_URI",
        f"postgresql+psycopg2://{POSTGRES_USER}:{POSTGRES_PASSWORD}@{POSTGRES_HOST}:{POSTGRES_PORT}/{POSTGRES_DB}"
    )
    SQLALCHEMY_TEST_DATABASE_URI: str = os.getenv(
        "SQLALCHEMY_TEST_DATABASE_URI",
        f"postgresql+psycopg2://{POSTGRES_USER}:{POSTGRES_PASSWORD}@{POSTGRES_HOST}:{POSTGRES_PORT}/{POSTGRES_TEST_DB}"
    )
    SQLALCHEMY_ASYNC_DATABASE_URI: str = os.getenv(
        "SQLALCHEMY_ASYNC_DATABASE_URI",
        f"postgresql+asyncpg://{POSTGRES_USER}:{POSTGRES_PASSWORD}@{POSTGRES_HOST}:{POSTGRES_PORT}/{POSTGRES_DB}"
    )
    SQLALCHEMY_ASYNC_TEST_DATABASE_URI: str = os.getenv(
        "SQLALCHEMY_ASYNC_TEST_DATABASE_URI",
        f"postgresql+asyncpg://{POSTGRES_USER}:{POSTGRES_PASSWORD}@{POSTGRES_HOST}:{POSTGRES_PORT}/{POSTGRES_TEST_DB}"
    )

    # Security settings
    SECRET_KEY: str = os.getenv("SECRET_KEY", "")

    # Redis settings
    REDIS_DB: int = int(os.getenv("REDIS_DB", 0))
    REDIS_HOST: str = os.getenv("REDIS_HOST", "localhost")
    REDIS_PORT: int = int(os.getenv("REDIS_PORT", 6379))

    # Celery settings
    CELERY_BROKER_URL: str = os.getenv("CELERY_BROKER_URL", "")
    CELERY_RESULT_BACKEND: str = os.getenv("CELERY_RESULT_BACKEND", "")

    # OpenAI settings
    API_KEY: str = os.getenv("API_KEY", "")
    BASE_URL: str = os.getenv("BASE_URL", "https://api.openai.com/v1")
    AI_MODEL: str = os.getenv("AI_MODEL", "gpt-4-turbo")

    # Telegram settings
    TELEGRAM_CHAT_ID: str = os.getenv("TELEGRAM_CHAT_ID", "")
    TELEGRAM_BOT_TOKEN: str = os.getenv("TELEGRAM_BOT_TOKEN", "")
    TELEGRAM_LOG_LEVEL: str = os.getenv("TELEGRAM_LOG_LEVEL", "WARNING")

    LOG_DIR: str = os.getenv("LOG_DIR", "logs")
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")

    # Token expiration settings
    ACCESS_TOKEN_TIME: int = int(os.getenv('ACCESS_TOKEN_TIME', 5))
    REFRESH_TOKEN_TIME: int = int(os.getenv('REFRESH_TOKEN_TIME', 7 * 24))

    # File paths
    BUNDLE_PATH: str = os.getenv("BUNDLE_PATH", "data/bundle")

    # OAuth settings
    GOOGLE_CLIENT_ID: str = os.getenv("GOOGLE_CLIENT_ID", "")
    GOOGLE_CLIENT_SECRET: str = os.getenv("GOOGLE_CLIENT_SECRET", "")
    LINKEDIN_CLIENT_ID: str = os.getenv("LINKEDIN_CLIENT_ID", "")
    LINKEDIN_CLIENT_SECRET: str = os.getenv("LINKEDIN_CLIENT_SECRET", "")

    # Frontend URL
    FRONTEND_URL: str = os.getenv("FRONTEND_URL", "http://localhost:3000")

    GUEST_LIMITED_ENDPOINTS: list[dict] = [
        {
            "path": "/api/vacancies/analyze",
            "method": "POST",
            "max_calls": 2
        },
        {
            "path": "/api/match/analyze",
            "method": "POST",
            "max_calls": 2
        },
        {
            "path": "/api/match/review/analyze",
            "method": "POST",
            "max_calls": 2
        },
        {
            "path": "/api/match/review/hallucination-check/analyze",
            "method": "POST",
            "max_calls": 2
        },
    ]

    @classmethod
    def is_google_configured(cls) -> bool:
        """Check if Google OAuth is configured."""
        return bool(cls.GOOGLE_CLIENT_ID and cls.GOOGLE_CLIENT_SECRET)

    @classmethod
    def is_linkedin_configured(cls) -> bool:
        """Check if LinkedIn OAuth is configured."""
        return bool(cls.LINKEDIN_CLIENT_ID and cls.LINKEDIN_CLIENT_SECRET)

    @classmethod
    def reload_prompts(cls) -> None:
        """Force reload of prompts."""
        cls.load_text_files.cache_clear()
        cls._PROMPTS = None

    @classmethod
    def reload_schemas(cls) -> None:
        """Force reload of schemas."""
        cls.load_json_files.cache_clear()
        cls._SCHEMAS = None

    @classmethod
    def validate_config(cls) -> bool:
        """Validate critical configuration values."""
        required_vars = [
            'SQLALCHEMY_DATABASE_URI',
            'SQLALCHEMY_TEST_DATABASE_URI',
            'SQLALCHEMY_ASYNC_DATABASE_URI',
            'SECRET_KEY',
            'API_KEY',
        ]

        missing = [var for var in required_vars if not getattr(cls, var, None)]

        if missing:
            logger.error(
                f"Missing required environment variables: {', '.join(missing)}"
            )
            return False

        if not cls.is_google_configured() and not cls.is_linkedin_configured():
            logger.warning("No OAuth providers configured")

        return True


# Initialize environment and validate config
setup_environment()
if not Config.validate_config():
    logger.warning(
        "Configuration validation failed. Some features may not work properly."
    )
