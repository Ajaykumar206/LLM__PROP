from contextlib import contextmanager
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from backend.utils.config import settings
from backend.utils.logging_config import logger

DATABASE_URL = settings.get_database_url()
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(
    DATABASE_URL,
    connect_args=connect_args,
    pool_pre_ping=True,
    pool_recycle=240,
    future=True,
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()
_DB_INITIALIZED = False


def init_db():
    global _DB_INITIALIZED
    from backend.db import models  # noqa: F401
    Base.metadata.create_all(bind=engine)
    if not _DB_INITIALIZED:
        logger.info(f"Database initialized ({DATABASE_URL.split('://')[0]}).")
        _DB_INITIALIZED = True


def get_db():
    if not _DB_INITIALIZED:
        init_db()
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@contextmanager
def db_session():
    if not _DB_INITIALIZED:
        init_db()
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
