"""Игровой ход в чате кампании (Задание 4).

Оркестратор решает, кто отвечает на реплику игрока:
  * НПС — если игрок обращается к персонажу (отыгрыш роли);
  * Мастер игры (Архитектор) — если нужно narrate события,
    выдать квест или описать мир кампании.
Результат сохраняется вmessages чата.
"""
import random
import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.llm import llm
from app.models import Campaign, Chat, Location, Message, NPC
from app.services import npc as npc_service
from app.services import orchestrator

_GM_SYSTEM = """Ты — Ведущий (Мастер игры) текстовой D&D-кампании.
Кампания: «{campaign}». Мир: «{world}».
Описывай сцену в 2-4 предложениях, веди повествование от третьего лица,
заканчивай вопросом или предложением действия для игрока.
Отвечай строго на русском языке (без слов на других языках), без мета-комментариев о том, что ты ИИ."""

_GM_FALLBACKS = [
    "*Ветер переносит запах дыма и влаги.* Дорога уходит в темноту — сделать привал или двинуться дальше?",
    "*Где-то вдали звякает железо о камень.* Вокруг прислушиваются. Что предпримешь?",
    "*Свеча дрожит, отбрасывая тени на стены.* Впереди неизвестность ждёт своего исследователя.",
]


async def _pick_npc_for_campaign(session: AsyncSession, campaign: Campaign) -> NPC | None:
    """Выбрать НПС кампании СЛУЧАЙНО: сначала жители её мира, затем любой.

    Раньше всегда брался первый найденный — поэтому диалог везде начинал
    один и тот же персонаж. Теперь кандидаты перемешиваются через func.random().
    """
    # НПС на локациях мира кампании
    if campaign.world_id is not None:
        loc_ids = select(Location.id).where(Location.world_id == campaign.world_id)
        npc_row = (
            await session.execute(
                select(NPC)
                .where(NPC.location_id.in_(loc_ids))
                .order_by(func.random())
                .limit(1)
            )
        ).scalars().first()
        if npc_row is not None:
            return npc_row
    return (
        await session.execute(select(NPC).order_by(func.random()).limit(1))
    ).scalars().first()


async def gm_narrate(session: AsyncSession, chat: Chat, campaign: Campaign, text: str) -> tuple[str, str, str]:
    """Реплика Мастера игры: LLM при наличии ключа, иначе шаблон.

    Возвращает (текст, движок, ошибка LLM если он падал).
    """
    engine = "llm"
    reply: str | None = None
    llm_error = ""
    if llm.available:
        try:
            reply = await llm.complete(
                system=_GM_SYSTEM.format(campaign=campaign.name, world=campaign.name),
                user=text,
                model=settings.ai_architect_model,
                temperature=0.7,
            )
        except Exception as exc:
            llm_error = str(exc)[:200]
            reply = None
    if not reply:
        engine = "heuristic"
        reply = random.choice(_GM_FALLBACKS)
    return reply, engine, llm_error


async def chat_turn(
    session: AsyncSession,
    chat: Chat,
    campaign: Campaign,
    text: str,
    player_name: str,
) -> dict:
    """Полный ход: оркестрация -> ответ НПС/Мастера -> сохранение в чат."""
    decision = await orchestrator.process_message(text)

    if not decision.safe:
        return {
            "blocked": True,
            "route": None,
            "reply": "⛔ Оркестратор отклонил сообщение (похоже на промпт-инъекцию). "
                     "Переформулируй реплику персонажа.",
        }

    result: dict
    if decision.route == "npc":
        npc_row = await _pick_npc_for_campaign(session, campaign)
        if npc_row is not None:
            # speak сам пишет реплики игрока и НПС в чат
            result = await npc_service.speak(
                session, npc_row.tag, text, chat_id=chat.id, player_name=player_name
            )
            return {"blocked": False, "route": "npc", **result}
        # НПС нет — падаем в режим Мастера
        decision.route = "architect"

    # --- ветка Архитектора (Мастер игры) ---
    reply, engine, llm_error = await gm_narrate(session, chat, campaign, text)
    session.add(Message(chat_id=chat.id, text=text, sender=player_name))
    session.add(Message(chat_id=chat.id, text=reply, sender="Мастер игры"))
    await session.commit()
    return {
        "blocked": False,
        "route": "architect",
        "engine": engine,
        "llm_error": llm_error,
        "reply": reply,
        "sender": "Мастер игры",
    }