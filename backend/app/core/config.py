from functools import lru_cache
from pathlib import Path
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).parent.parent.parent / ".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    # App
    SECRET_KEY: Optional[str] = None
    JWT_EXPIRE_MINUTES: int = 480
    APP_NAME: str = "amzur-ai-chat"
    ENVIRONMENT: str = "development"
    FRONTEND_URL: str = "http://localhost:5173"

    # Database
    DATABASE_URL: Optional[str] = None

    # Amzur LiteLLM Proxy
    LITELLM_PROXY_URL: Optional[str] = None
    LITELLM_API_KEY: Optional[str] = None
    LITELLM_VIRTUAL_KEY: Optional[str] = None
    LLM_MODEL: str = "gemini/gemini-2.5-flash"
    LLM_MAX_TOKENS: int = 8192
    LITELLM_EMBEDDING_MODEL: str = "text-embedding-3-large"
    IMAGE_GEN_MODEL: str = "gemini/imagen-4.0-fast-generate-001"
    LITELLM_USER_ID: Optional[str] = None
    LITELLM_DEPARTMENT: Optional[str] = None
    LITELLM_ENVIRONMENT: Optional[str] = None

    # Google OAuth
    GOOGLE_CLIENT_ID: Optional[str] = None
    GOOGLE_CLIENT_SECRET: Optional[str] = None
    GOOGLE_REDIRECT_URI: Optional[str] = None

    # ChromaDB
    CHROMA_PERSIST_DIR: str = "./chroma_db"

    # Google Sheets
    GOOGLE_SERVICE_ACCOUNT_JSON: Optional[str] = None

    # File uploads
    MAX_UPLOAD_MB: int = 20
    UPLOAD_DIR: str = "./uploads"


def get_settings() -> Settings:
    return Settings()


settings = get_settings()
