# app/database.py (Updated - Add init_db function)
import os
from dotenv import load_dotenv
from sqlalchemy.orm import sessionmaker, declarative_base
from sqlalchemy import create_engine
from app.config import settings
from app.logger import get_logger

load_dotenv()

Base = declarative_base()
log = get_logger(__name__)

DATABASE_URL = settings.DATABASE_URL
engine = create_engine(DATABASE_URL, echo=False)
session = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def get_db():
    db = session()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """Initialize database tables."""
    try:
        Base.metadata.create_all(bind=engine)
        log.info("✅ Database tables created successfully!")
    except Exception as e:
        log.error(f"❌ Error creating database tables: {e}")
        raise