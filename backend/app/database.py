"""MySQL connection using SQLAlchemy."""

from datetime import UTC, datetime

from sqlalchemy import MetaData, create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.config import get_settings

engine = create_engine(
    get_settings().database_url,
    pool_pre_ping=True,  # replace connections that MySQL has closed
    pool_recycle=3600,
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    # Predictable constraint names make migrations and MySQL errors easier to read.
    metadata = MetaData(
        naming_convention={
            "ix": "ix_%(table_name)s_%(column_0_N_name)s",
            "uq": "uq_%(table_name)s_%(column_0_N_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s",
            "pk": "pk_%(table_name)s",
        }
    )


def utcnow() -> datetime:
    """MySQL DATETIME has no time zone, so every timestamp is stored in UTC."""
    return datetime.now(UTC).replace(tzinfo=None, microsecond=0)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()  # also rolls back anything that was not committed
