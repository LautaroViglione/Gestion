import os
from pathlib import Path
from dotenv import load_dotenv

# Carga .env de backend/ y, si falta algo, toma variables del .env raiz
BASE_DIR = Path(__file__).resolve().parents[1]
ROOT_DIR = BASE_DIR.parent
load_dotenv(BASE_DIR / ".env")
load_dotenv(ROOT_DIR / ".env")

PG_USER = os.getenv("POSTGRES_USER", "flowable")
PG_PASS = os.getenv("POSTGRES_PASSWORD", "flowable")
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    f"postgresql+psycopg2://{PG_USER}:{PG_PASS}@localhost:5433/institucion",
)

FLOWABLE_REST_URL = os.getenv(
    "FLOWABLE_REST_URL",
    "http://localhost:8080/flowable-ui/process-api",
)
FLOWABLE_REST_USUARIO = os.getenv("FLOWABLE_REST_USUARIO", "admin")
FLOWABLE_REST_CLAVE = os.getenv("FLOWABLE_REST_CLAVE", "test")
