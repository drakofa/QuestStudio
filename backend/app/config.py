"""Конфигурация приложения QuestStudio."""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Настройки читаются из файла .env (не попадает в git)."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    postgres_db: str = "queststudio"
    postgres_user: str = "quest_user"
    postgres_password: str = "qs_dev_pass_2026"
    database_url: str = (
        "postgresql+asyncpg://quest_user:qs_dev_pass_2026@localhost:5432/queststudio"
    )

    ai_provider: str = "openai"
    ai_api_key: str = ""
    ai_model: str = "gpt-4o-mini"


settings = Settings()