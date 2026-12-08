"""Configuration loaded from environment variables (see .env.example)."""
import os
from datetime import timedelta
from urllib.parse import quote_plus

from dotenv import load_dotenv

load_dotenv()


def _required(name):
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name} (see .env.example)")
    return value


class Config:
    SECRET_KEY = _required("SECRET_KEY")
    JWT_SECRET_KEY = _required("JWT_SECRET_KEY")
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(minutes=int(os.environ.get("JWT_EXPIRES_MINUTES", "60")))

    SQLALCHEMY_DATABASE_URI = (
        f"mysql+pymysql://{quote_plus(_required('DB_USER'))}:{quote_plus(_required('DB_PASSWORD'))}"
        f"@{os.environ.get('DB_HOST', 'localhost')}:{os.environ.get('DB_PORT', '3306')}"
        f"/{os.environ.get('DB_NAME', 'health_monitoring_system')}?charset=utf8mb4"
    )
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True, "pool_recycle": 280}
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Origins allowed to call the API from a browser (comma separated)
    CORS_ORIGINS = [o.strip() for o in os.environ.get(
        "CORS_ORIGINS", "http://127.0.0.1:5500,http://localhost:5500,http://localhost:8000"
    ).split(",") if o.strip()]

    MAX_CONTENT_LENGTH = 1024 * 1024  # reject request bodies over 1 MB