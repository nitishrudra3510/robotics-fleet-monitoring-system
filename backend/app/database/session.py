from pathlib import Path

from sqlalchemy import create_engine, event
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
    engine = create_engine(url, connect_args=connect_args, pool_pre_ping=True)
    if url.get_backend_name() == "sqlite":
        @event.listens_for(engine, "connect")
        def enable_sqlite_foreign_keys(dbapi_connection, _) -> None:
            cursor = dbapi_connection.cursor()
            try:
                cursor.execute("PRAGMA foreign_keys=ON")
            finally:
                cursor.close()
    return engine


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
