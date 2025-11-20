"""Configuration management using pydantic-settings"""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables"""

    # Ollama Cloud API
    OLLAMA_API_KEY: str
    OLLAMA_BASE_URL: str = "https://ollama.com/v1"

    # Server settings
    REQUEST_TIMEOUT: float = 120.0
    LOG_LEVEL: str = "INFO"
    ENVIRONMENT: str = "development"

    # Rate limiting (Phase 4)
    RATE_LIMIT_RPM: int = 60
    RATE_LIMIT_RPD: int = 1000

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
    )


# Global settings instance
settings = Settings()
