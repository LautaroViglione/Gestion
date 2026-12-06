from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from app.config import DATABASE_URL

engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def verificar_conexion_bd() -> bool:
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    return True
