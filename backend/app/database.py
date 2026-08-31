import os

from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

# Defaults to a local SQLite file so the project runs with no setup. Point
# DATABASE_URL at Postgres (or anything else SQLAlchemy speaks) to swap the
# database without touching application code.
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./wtstats.db")

# check_same_thread is a SQLite-only quirk: FastAPI serves requests from a
# thread pool, and SQLite otherwise refuses a connection used off the thread
# that created it. Other databases must not receive this argument.
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def get_db():
    """FastAPI dependency: one session per request, always closed."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
