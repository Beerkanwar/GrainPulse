import os
import logging
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker, declarative_base
from app.core.config import settings

logger = logging.getLogger("grainpulse.db")

raw_db_url = settings.DATABASE_URL
connect_args = {}

# Ensure SQLite path resolves to project root if relative
from app.core.config import PROJECT_ROOT
project_root = PROJECT_ROOT
sqlite_default_path = os.path.join(project_root, "grainpulse.db").replace("\\", "/")

if raw_db_url.startswith("sqlite"):
    connect_args = {"check_same_thread": False}
    if raw_db_url in ("sqlite:///./grainpulse.db", "sqlite:///grainpulse.db"):
        database_url = f"sqlite:///{sqlite_default_path}"
    else:
        database_url = raw_db_url
elif raw_db_url.startswith("postgresql"):
    connect_args = {"connect_timeout": 3}
    database_url = raw_db_url
else:
    database_url = raw_db_url

try:
    engine = create_engine(
        database_url,
        connect_args=connect_args,
        pool_pre_ping=True
    )
    # Test connection
    with engine.connect() as conn:
        pass
except Exception as e:
    if settings.APP_ENV in ("production", "prod"):
        logger.critical(f"FATAL: Database connection to '{database_url}' failed in production: {e}")
        raise RuntimeError(f"Database connection failed in production environment: {e}") from e
    logger.warning(f"Could not connect to configured DATABASE_URL ({database_url}). Falling back to local SQLite database: {e}")
    database_url = f"sqlite:///{sqlite_default_path}"
    connect_args = {"check_same_thread": False}
    engine = create_engine(
        database_url,
        connect_args=connect_args,
        pool_pre_ping=True
    )

# Enable foreign keys for SQLite
if database_url.startswith("sqlite"):
    @event.listens_for(engine, "connect")
    def set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
