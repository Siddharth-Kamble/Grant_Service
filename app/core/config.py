from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    DATABASE_URL: str = "postgresql+asyncpg://postgres:1535@localhost:5432/grant_service"
    DATABASE_SCHEMA: str = "grants_svc"
    LOG_LEVEL: str = "INFO"
    APP_ENV: str = "development"


settings = Settings()
