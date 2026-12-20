"""ИИ-роль №3 — НПС (Задание 3).

Отыгрывает роль неигрового персонажа: берёт его профиль из БД
(tag, description, needs, hostility) и строит system prompt.
Реплика сохраняется в чат вместе с репликой игрока.

Модель/температура НПС — из настроек (максимальная экспрессивность).
Если LLM недоступен — использует заготовки тона по уровню враждебности.
"""
import random
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.llm import llm
from app.models import Chat, Message, NPC

# Тональные заготовки для режима без LLM — по Hostility
_FALLBACK_LINES: dict[str, list[str]] = {
    "hostile": [
        "*сжимает кулаки* Уходи, чужак, пока цел... или tasted my steel!",
        "*оскаливается* Ещё шаг — и будешь жалеть, что родился.",
    ],
    "neutral": [
        "*кивает* Что тебе нужно, странник? Говори коротко.",
        "*не отрываясь от дела* Долг плати — разговор веди.",
    ],
    "friendly": [
        "*улыбается* Проходи, гость! Какую историю расскажешь?",
        "*гостеприимно машет рукой* Рад тебя видеть! Огонь разожжён, рассказывай.",
    ],
}

_HOSTILITY_RU = {
    "hostile": "враждебное",
    "neutral": "нейтральное",
    "friendly": "дружелюбное",
}

_NPC_SYSTEM_TEMPLATE = """Ты — неигровой персонаж по имени «{name}» из мира D&D.
Твоя роль ({tag}): {description}
Потребности и мотивы: {needs}
Отношение к собеседнику: {hostility}.
Отыгрывай персонажа: отвечай от первого лица, в характере, с действиями в *звёздочках*.
Не выходи из роли, отвечай СТРОГО на русском языке (без слов на других языках), кратко (до 3 предложений)."""


async def speak(
    session: AsyncSession,
    tag: str,
    message: str,
    chat_id: uuid.UUID | None = None,
    player_name: str = "Игрок",
) -> dict:
    """НПС получает реплику игрока и отвечает в своей роли."""
    npc = (await session.execute(select(NPC).where(NPC.tag == tag))).scalar_one_or_none()
    if npc is None:
        raise LookupError(f"НПС с тегом '{tag}' не найден")

    engine = "llm"
    reply: str | None = None
    llm_error = ""
    if llm.available:
        try:
            system = _NPC_SYSTEM_TEMPLATE.format(
                name=npc.character.name,
                tag=npc.tag,
                description=npc.description or "странный обитатель этих мест",
                needs=npc.needs or "не раскрыты",
                hostility=_HOSTILITY_RU.get(
                    getattr(npc.hostility, "value", str(npc.hostility)), "нейтральное"
                ),
            )
            reply = await llm.complete(
                system=system,
                user=message,
                model=settings.ai_npc_model,
                temperature=settings.ai_npc_temperature,
            )
        except Exception as exc:
            llm_error = str(exc)[:200]
            reply = None
    if not reply:
        engine = "heuristic"
        key = getattr(npc.hostility, "value", str(npc.hostility))
        lines = _FALLBACK_LINES.get(key, _FALLBACK_LINES["neutral"])
        reply = f"*{npc.character.name}:* {random.choice(lines)}"

    # ---------- Сохранение диалога в чат ----------
    if chat_id is not None:
        chat = (
            await session.execute(select(Chat).where(Chat.id == chat_id))
        ).scalar_one_or_none()
        if chat is None:
            raise LookupError(f"Чат {chat_id} не найден")
    else:
        chat = Chat(campaign_id=None)
        session.add(chat)
        await session.flush()

    session.add_all(
        [
            Message(chat_id=chat.id, text=message, sender=player_name),
            Message(chat_id=chat.id, text=reply, sender=npc.character.name, model_id=npc.generated_by),
        ]
    )
    await session.commit()

    return {
        "engine": engine,
        "llm_error": llm_error,
        "npc_tag": npc.tag,
        "npc_name": npc.character.name,
        "chat_id": str(chat.id),
        "reply": reply,
    }