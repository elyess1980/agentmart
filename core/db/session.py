"""Database connection and session factory for AgentMart."""

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from core.config import settings

# check_same_thread=False is needed for SQLite used by a web server.
engine = create_engine(
    settings.database_url,
    connect_args={"check_same_thread": False},
    echo=False,
)

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
