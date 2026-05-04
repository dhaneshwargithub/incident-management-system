"""
config.py — Application settings loaded from environment variables using Pydantic BaseSettings.
All configuration values are strongly typed and validated at startup.
"""

from pydantic_settings import BaseSettings
from pydantic import Field
from functools import lru_cache


class Settings(BaseSettings):
    """Central configuration class — reads all values from .env file."""

    # PostgreSQL
    postgres_url: str = Field(
        default="postgresql+asyncpg://postgres:password@localhost:5432/ims_db",
        description="Async PostgreSQL connection string",
    )

    # MongoDB
    mongo_url: str = Field(
        default="mongodb://localhost:27017",
        description="MongoDB connection string",
    )
    mongo_db: str = Field(default="ims_signals", description="MongoDB database name")

    # Redis
    redis_url: str = Field(
        default="redis://localhost:6379", description="Redis connection string"
    )

    # Application
    app_host: str = Field(default="0.0.0.0", description="FastAPI bind host")
    app_port: int = Field(default=8000, description="FastAPI bind port")

    # Rate Limiting
    rate_limit: str = Field(
        default="1000/minute", description="slowapi rate limit string"
    )

    # Debouncing
    debounce_window_seconds: int = Field(
        default=10, description="Debounce time window in seconds"
    )
    debounce_threshold: int = Field(
        default=100, description="Number of signals to trigger debounce warning"
    )

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8", "extra": "ignore"}


@lru_cache()
def get_settings() -> Settings:
    """Return cached Settings instance. Reads .env on first call."""
    return Settings()


# Module-level singleton for easy import
settings: Settings = get_settings()
