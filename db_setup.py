import os
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

# in prod this would be postgres URL, using sqlite for local buildathon demo
DB_URL = os.getenv("DB_URL", "sqlite:///./rzp_demo.db")

engine = create_engine(
    DB_URL,
    connect_args={"check_same_thread": False},
    echo=False
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# fast dependency injection for fastapi
def fetch_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def build_tables():
    Base.metadata.create_all(bind=engine)