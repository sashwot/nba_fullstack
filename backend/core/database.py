from sqlalchemy import create_engine
from sqlalchemy.exc import OperationalError
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from core.config import get_settings
import logging
import time

settings = get_settings()
log = logging.getLogger(__name__)

connect_args = {}
if settings.DB_SSL:
    connect_args["ssl"] = {"ca": settings.DB_SSL_CA} if settings.DB_SSL_CA else {}

engine = create_engine(
    settings.DATABASE_URL,
    pool_pre_ping=True,
    pool_recycle=3600,
    echo=settings.ENV == "development",
    connect_args=connect_args,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# Function: get_db
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# Function: create_tables
def create_tables(retries=None):
    retry_count = retries or settings.DB_CONNECT_RETRIES

    for attempt in range(1, retry_count + 1):
        try:
            Base.metadata.create_all(bind=engine)
            return
        except OperationalError:
            if attempt == retry_count:
                raise
            log.warning(
                "Database not ready; retrying in %s seconds (%s/%s)",
                settings.DB_CONNECT_RETRY_SECONDS,
                attempt,
                retry_count,
            )
            time.sleep(settings.DB_CONNECT_RETRY_SECONDS)
