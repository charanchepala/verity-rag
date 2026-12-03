from pydantic import SecretStr, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):

    # Database configuration
    DATABASE_URL: str

    # LLM provider configuration
    LLM_PROVIDER: str = "groq"

    # Groq configuration
    GROQ_API_KEY: SecretStr | None = None
    GROQ_MODEL: str = "openai/gpt-oss-120b"

    # Generation configuration
    LLM_MAX_TOKENS: int = Field(default=1024, gt=0)
    LLM_TIMEOUT: int = Field(default=60, gt=0)

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )


settings = Settings()