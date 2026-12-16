from typing import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings


class Base(DeclarativeBase):
    pass


def build_engine(database_url: str | None = None):
    settings = get_settings()
    url = database_url or settings.DATABASE_URL
    connect_args = {}
    engine_kwargs = {"pool_pre_ping": True}

    if url.startswith("sqlite"):
        connect_args = {"check_same_thread": False}
    else:
        engine_kwargs["pool_recycle"] = 1800
        engine_kwargs["pool_size"] = 10
        engine_kwargs["max_overflow"] = 20

    eng = create_engine(url, connect_args=connect_args, **engine_kwargs)

    if url.startswith("sqlite"):
        @event.listens_for(eng, "connect")
        def _enable_sqlite_fks(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return eng


engine = build_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db(target_engine=None) -> None:
    from app import models  # noqa: F401
    from app.models.entities import Role

    eng = target_engine or engine
    Base.metadata.create_all(bind=eng)

    # Ensure core roles always exist
    LocalSession = sessionmaker(bind=eng)
    with LocalSession() as db:
        default_roles = [
            (1, "admin", "Company Administrator with full configuration and oversight rights"),
            (2, "technician", "Field Technician / Employee performing work and submitting evidence"),
            (3, "supervisor", "Supervisor / Quality Inspector reviewing evidence and approving work"),
        ]
        for rid, name, desc in default_roles:
            existing = db.query(Role).filter(Role.name == name).first()
            if not existing:
                db.add(Role(id=rid, name=name, description=desc))
        db.commit()
