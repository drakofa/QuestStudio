"""Общий клиент LLM для всех трёх ИИ-ролей (Задание 3).

Роли получают разные модели и температуры из настроек (.env):
оркестратор, архитектор, нПС. Если AI_API_KEY не задан, клиент
переходит в режим разработки — сервисы используют эвристические
заглушки, чтобы инфраструктура работала без внешних API.
"""
import json
import re

import httpx
from openai import AsyncOpenAI

from app.config import settings

_JSON_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.MULTILINE)


def _extract_json_object(raw: str) -> dict:
    """Достаёт JSON из ответа LLM.

    Модели иногда обёртывают JSON текстом или markdown-заборчиками —
    сначала пробуем прямой парсинг, потом самый внешний блок {…}.
    """
    cleaned = _JSON_FENCE.sub("", raw).strip()
    try:
        result = json.loads(cleaned)
        if isinstance(result, dict):
            return result
    except json.JSONDecodeError:
        pass
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start == -1 or end <= start:
        raise ValueError(f"В ответе модели нет JSON-объекта: {cleaned[:120]!r}")
    result = json.loads(cleaned[start : end + 1])
    if not isinstance(result, dict):
        raise ValueError("Модель вернула не объект JSON")
    return result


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
        max_tokens: int = 4096,
    ) -> str:
        """Запрос к чат-completions API.

        Лимит 4096 вместо 1024: модели с «размышлением» (reasoning,
        например qwen4-35b-a3b) могут потратить весь бюджет на внутренние
        рассуждения и оборвать ответ до его появления.
        """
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
        return _extract_json_object(raw)

    async def list_models(self) -> list[str]:
        """Список моделей провайдера через сырой HTTP (устойчиво к нестандартным ответам)."""
        if not self._client:
            raise RuntimeError("AI_API_KEY не настроен")
        resp = await self._client.get("/models", cast_to=httpx.Response)
        payload = resp.json()
        data = payload.get("data", payload) if isinstance(payload, dict) else payload
        ids: list[str] = []
        for item in data if isinstance(data, list) else []:
            if isinstance(item, dict) and item.get("id"):
                ids.append(str(item["id"]))
            elif isinstance(item, str):
                ids.append(item)
            elif isinstance(item, (list, tuple)) and item:
                ids.append(str(item[0]))
        return sorted(ids)


#: Синглтон клиента для всего приложения
llm = LLMClient()