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

    # --- Задание 3: отдельные модели и настройки для каждой ИИ-роли ---
    # Базовый URL OpenAI-совместимого API (например, туннель AITUNNEL):
    # пусто = официальный https://api.openai.com/v1
    ai_base_url: str = ""
    # Оркестратор: быстрый дешёвый классификатор, температура минимальна
    ai_orchestrator_model: str = "gpt-4o-mini"
    ai_orchestrator_temperature: float = 0.0
    # Архитектор: мощная модель для генерации миров, креативность выше
    ai_architect_model: str = "gpt-4o"
    ai_architect_temperature: float = 0.8
    # НПС: отыгрыш роли, максимальная экспрессивность
    ai_npc_model: str = "gpt-4o-mini"
    ai_npc_temperature: float = 0.9

    # --- Задание 4: аутентификация (JWT) ---
    jwt_secret: str = "dev-secret-change-me-in-production"
    jwt_expire_days: int = 7


settings = Settings()