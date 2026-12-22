"""
database.py
------------
SQLAlchemy engine/session setup. Uses connection pooling and a
FastAPI dependency (get_db) so every request gets its own session
that is guaranteed to close, preventing connection leaks.
"""

import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

# ---------------------------------------------------------------------
# Connection settings - override with real values via environment
# variables in production. Never hardcode credentials in real apps.
# ---------------------------------------------------------------------
DB_USER = os.getenv("DB_USER", "root")
DB_PASSWORD = os.getenv("DB_PASSWORD", "#amaan2736h")
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = os.getenv("DB_PORT", "3306")
DB_NAME = os.getenv("DB_NAME", "esports_db")

DATABASE_URL = (
    f"mysql+mysqlconnector://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
)

# pool_pre_ping avoids "MySQL server has gone away" errors on idle connections
# pool_recycle prevents stale connections from being reused after MySQL's wait_timeout
engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    pool_recycle=3600,
    pool_size=10,
    max_overflow=20,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def get_db():
    """
    FastAPI dependency that yields a database session and guarantees
    it is closed after the request finishes, even if an exception
    is raised. This is the recommended pattern to avoid connection leaks.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
