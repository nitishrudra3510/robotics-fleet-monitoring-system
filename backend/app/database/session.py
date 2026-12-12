from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import DATABASE_URL


def create_database_engine(database_url: str | None = None) -> Engine:
    url = make_url(database_url or DATABASE_URL)
    if url.get_backend_name() == "sqlite":
        database = url.database
        is_memory_database = database in (None, "", ":memory:") or (
            url.query.get("mode") == "memory"
        )
        if database and not is_memory_database and not database.startswith("file:"):
            Path(database).parent.mkdir(parents=True, exist_ok=True)

    connect_args = (
        {"check_same_thread": False} if url.get_backend_name() == "sqlite" else {}
    )
    return create_engine(url, connect_args=connect_args, pool_pre_ping=True)


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
