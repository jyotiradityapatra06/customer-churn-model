"""
SQLAlchemy engine factory reading PostgreSQL credentials from the project .env file.
"""
from __future__ import annotations

import os
from urllib.parse import quote_plus

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from src.utils.config import (
    DEFAULT_POSTGRES_DB,
    DEFAULT_POSTGRES_HOST,
    DEFAULT_POSTGRES_PORT,
    DEFAULT_POSTGRES_USER,
    ENV_DATABASE_URL,
    ENV_FILE_PATH,
    ENV_POSTGRES_DB,
    ENV_POSTGRES_HOST,
    ENV_POSTGRES_PASSWORD,
    ENV_POSTGRES_PORT,
    ENV_POSTGRES_USER,
)
from src.utils.logging_config import get_logger

load_dotenv(dotenv_path=ENV_FILE_PATH)
logger = get_logger(__name__)


def get_database_url() -> str:
    """Build a URL-encoded PostgreSQL SQLAlchemy connection URL from environment."""
    explicit_url = os.getenv(ENV_DATABASE_URL)
    if explicit_url:
        return explicit_url

    host = os.getenv(ENV_POSTGRES_HOST, DEFAULT_POSTGRES_HOST)
    port = os.getenv(ENV_POSTGRES_PORT, DEFAULT_POSTGRES_PORT)
    db = os.getenv(ENV_POSTGRES_DB, DEFAULT_POSTGRES_DB)
    user = quote_plus(os.getenv(ENV_POSTGRES_USER, DEFAULT_POSTGRES_USER))
    password_raw = os.getenv(ENV_POSTGRES_PASSWORD, "")
    if not password_raw:
        logger.warning(
            "%s is not set in environment or %s; PostgreSQL authentication may fail.",
            ENV_POSTGRES_PASSWORD,
            ENV_FILE_PATH.name,
        )
    password = quote_plus(password_raw)
    return f"postgresql+psycopg2://{user}:{password}@{host}:{port}/{db}"


def get_engine() -> Engine:
    """Return a SQLAlchemy 2.x engine with connection pre-ping enabled."""
    return create_engine(get_database_url(), future=True, pool_pre_ping=True)


def verify_connection(engine: Engine) -> str:
    """Verify database connectivity and return the PostgreSQL server version string."""
    with engine.connect() as conn:
        version = conn.execute(text("SELECT version();")).scalar_one()
    return str(version)
