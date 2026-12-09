from pydantic import SecretStr, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):

    # Database configuration
    DATABASE_URL: str
    AUTH_SECRET: SecretStr | None = None
    AUTH_COOKIE_SECURE: bool = False
    CORS_ORIGINS: list[str] = Field(default_factory=list)
    AUTH_TOKEN_SECONDS: int = Field(default=3600, ge=60, le=86400)
    MAX_UPLOAD_BYTES: int = Field(default=20 * 1024 * 1024, gt=0)
    MAX_UPLOAD_PAGES: int = Field(default=250, gt=0)

    # LLM provider configuration
    LLM_PROVIDER: str = "groq"

    # Groq configuration
    GROQ_API_KEY: SecretStr | None = None
    GROQ_MODEL: str = "openai/gpt-oss-120b"

    # Generation configuration
    LLM_MAX_TOKENS: int = Field(default=1024, gt=0)
    LLM_TIMEOUT: int = Field(default=60, gt=0)
    GROQ_REQUESTS_PER_MINUTE: int = Field(default=8, gt=0)

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )


settings = Settings()
