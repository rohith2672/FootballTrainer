import os
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase
from src.db_url import sqlalchemy_url

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")


class Base(DeclarativeBase):
    pass


if DATABASE_URL:
    engine = create_engine(sqlalchemy_url(DATABASE_URL), pool_pre_ping=True)
    SessionLocal = sessionmaker(bind=engine)
else:
    engine = None
    SessionLocal = None


class DatabaseNotConfigured(EnvironmentError):
    pass


def get_db():
    if SessionLocal is None:
        raise DatabaseNotConfigured("DATABASE_URL is not set — copy .env.example to .env")
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
