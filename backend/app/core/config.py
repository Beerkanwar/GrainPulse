from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field
from typing import Optional
import os

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
ENV_PATH = os.path.join(PROJECT_ROOT, ".env")
if not os.path.exists(ENV_PATH):
    # Fallback to backend dir or current dir
    ENV_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), ".env")

class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ENV_PATH,
        env_file_encoding="utf-8",
        extra="ignore"
    )

    APP_NAME: str = "GrainPulse"
    APP_ENV: str = "development"
    DEBUG: bool = True
    SECRET_KEY: str = "grainpulse-dev-secret-key-change-in-production-bsaipl"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 480

    # Database Configuration: PostgreSQL default, fallback to SQLite if needed
    DATABASE_URL: str = Field(
        default="postgresql://grainpulse_user:grainpulse_secure_pass@localhost:5432/grainpulse_db",
        validation_alias="DATABASE_URL"
    )

    # CORS Allowed Origins
    CORS_ORIGINS: list[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    # Demo Data Seeding Flag
    SEED_DEMO_DATA: bool = True

    # Redis & Celery
    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/0"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/0"

    # Regional & Plant settings
    APP_TIMEZONE: str = "Asia/Kolkata"
    CURRENCY_CODE: str = "INR"
    CURRENCY_SYMBOL: str = "₹"
    DEFAULT_STANDARD_TEMP_C: float = 20.0

    # Storage
    STORAGE_BACKEND: str = "local"
    STORAGE_DIR: str = os.path.join(PROJECT_ROOT, "storage", "uploads")
    EXPORTS_DIR: str = os.path.join(PROJECT_ROOT, "storage", "exports")
    MAX_UPLOAD_SIZE_MB: int = 25

    # Plant Context
    DEFAULT_PLANT_CODE: str = "BOKARO"
    DEFAULT_PLANT_NAME: str = "Bokaro Spirits & Allied Industries Plant"

settings = Settings()

# In production, enforce strong SECRET_KEY
if settings.APP_ENV in ("production", "prod"):
    if settings.SECRET_KEY == "grainpulse-dev-secret-key-change-in-production-bsaipl" or len(settings.SECRET_KEY) < 32:
        raise ValueError(
            "CRITICAL SECURITY CONFIGURATION: A secure, unique SECRET_KEY of at least 32 characters "
            "must be configured in environment variables for production mode."
        )

# Ensure storage directories exist
os.makedirs(settings.STORAGE_DIR, exist_ok=True)
os.makedirs(settings.EXPORTS_DIR, exist_ok=True)
