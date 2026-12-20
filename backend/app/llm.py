"""Общий клиент LLM для всех трёх ИИ-ролей (Задание 3).

Роли получают разные модели и температуры из настроек (.env):
оркестратор, архитектор, нПС. Если AI_API_KEY не задан, клиент
переходит в режим разработки — сервисы используют эвристические
заглушки, чтобы инфраструктура работала без внешних API.
"""
import json
import re

from openai import AsyncOpenAI

from app.config import settings

_JSON_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.MULTILINE)


class LLMClient:
    """Обёртка над OpenAI-совместимым API."""

    # Ключи-заглушки из шаблонов .env/.env.example — не считаются рабочими
    _PLACEHOLDER_PREFIXES = ("sk-place", "sk-CHANGE", "sk-...")

    def __init__(self) -> None:
        key = settings.ai_api_key.strip()
        real_key = (
            key
            and not any(key.startswith(p) for p in self._PLACEHOLDER_PREFIXES)
        )
        self._client = (
            AsyncOpenAI(
                api_key=key,
                base_url=settings.ai_base_url or None,  # туннель AITUNNEL и др.
            )
            if real_key
            else None
        )

    @property
    def available(self) -> bool:
        """True, если API-ключ настроен и LLM можно вызывать."""
        return self._client is not None

    async def complete(
        self,
        *,
        system: str,
        user: str,
        model: str,
        temperature: float = 0.7,
        max_tokens: int = 1024,
    ) -> str:
        if not self._client:
            raise RuntimeError("AI_API_KEY не настроен — LLM недоступен")
        response = await self._client.chat.completions.create(
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        )
        return (response.choices[0].message.content or "").strip()

    async def complete_json(
        self,
        *,
        system: str,
        user: str,
        model: str,
        temperature: float = 0.0,
    ) -> dict:
        """Запрос с ожидаемым JSON-ответом; бросает исключение при сбое формата."""
        raw = await self.complete(
            system=system, user=user, model=model, temperature=temperature
        )
        cleaned = _JSON_FENCE.sub("", raw).strip()
        return json.loads(cleaned)

    async def list_models(self):
        """Список моделей, доступных через провайдера/туннель."""
        if not self._client:
            raise RuntimeError("AI_API_KEY не настроен")
        page = await self._client.models.list()
        return page


#: Синглтон клиента для всего приложения
llm = LLMClient()