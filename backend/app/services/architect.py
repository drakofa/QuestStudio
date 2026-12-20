"""ИИ-роль №2 — АРХИТЕКТОР (Задание 3).

Создаёт кампанию и игровой мир: наполняет его локациями и генерирует
первые квесты. Результат сохраняются в PostgreSQL (campaigns, worlds,
locations, quests) с пометкой, какая ИИ-модель его сгенерировала.

Модель/температура архитектора — из настроек (креативный режим).
Если LLM недоступен — генерируется по шаблонам-заготовкам.
"""
import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.llm import llm
from app.models import AiModel, Campaign, Character, Hostility, Location, NPC, Quest, User, World

ARCHITECT_MODEL_CODE = "architect"

_ARCHITECT_SYSTEM = """Ты — Архитектор игровых миров для QuestStudio (D&D 5e).
По запросу пользователя создай кампанию и мир. Верни СТРОГО JSON:
{
  "campaign": {"name": "...", "description": "..."},
  "world":    {"name": "...", "history": "..."},
  "locations": [{"name": "...", "description": "..."}],   // 2-4 штуки
  "quests":    [{"title": "...", "description": "..."}],  // 2-3 первых квеста
  "npcs":      [{"name": "...", "description": "...", "needs": "...",
                 "hostility": "friendly|neutral|hostile"}] // 2-3 жителя этого мира
}
Ответ только на русском, без пояснений вне JSON."""


async def _get_architect_model(session: AsyncSession) -> AiModel | None:
    return (
        await session.execute(
            select(AiModel).where(AiModel.code == ARCHITECT_MODEL_CODE)
        )
    ).scalar_one_or_none()


async def _demo_user(session: AsyncSession) -> User:
    """Пользователь по умолчанию для разработки (или первый найденный)."""
    user = (await session.execute(select(User).limit(1))).scalar_one_or_none()
    if user is None:
        user = User(username="demo_player", email="demo@queststudio.app", password="dev")
        session.add(user)
        await session.flush()
    return user


def _fallback_content(request_text: str) -> dict[str, Any]:
    """Шаблонная генерация, когда LLM не настроен."""
    theme = request_text.strip()[:80] or "забытое королевство"
    return {
        "campaign": {
            "name": f"Кампания: {theme}",
            "description": f"Авто-сгенерированная кампания по запросу: «{theme}».",
        },
        "world": {
            "name": "Эльдера",
            "history": (
                "В мире Эльдера древние империи рухнули из-за магии Разлома. "
                "Сейчас границами правят гильдии, а бои молчат."
            ),
        },
        "locations": [
            {"name": "Город Врата Рассвета", "description": "Торговый порт с фортами на скалах."},
            {"name": "Лес Шёплота", "description": "Древний лес, хранящий память павших королей."},
        ],
        "quests": [
            {"title": "Пропавшая карета", "description": "На пути через Лес Шёплота исчезла карета золотого купца."},
            {"title": "Колонна дыма", "description": "Разведчики доложили о дыме над старым фортом."},
        ],
        "npcs": [
            {
                "name": "Марта Пристальщица",
                "description": "Пожилой смотритель причала, знающая каждый корабль в порту.",
                "needs": "хочет узнать, кто возит ночью грузы мимо таможни",
                "hostility": "neutral",
            },
            {
                "name": "Велена Прорицательница",
                "description": "Нищая гадалка, читающая карты у старых ворот.",
                "needs": "ищет смельчака, готового выслушать её предсказания",
                "hostility": "friendly",
            },
        ],
    }


async def generate_campaign(
    session: AsyncSession,
    request_text: str,
    owner: User | None = None,
) -> dict[str, Any]:
    """Создать кампанию + мир + локации + квесты и сохранить в БД."""
    model_row = await _get_architect_model(session)

    # ---------- Контент: LLM или шаблон ----------
    engine = "llm"
    content: dict[str, Any] | None = None
    llm_error = ""
    if llm.available:
        try:
            content = await llm.complete_json(
                system=_ARCHITECT_SYSTEM,
                user=request_text[:1500],
                model=settings.ai_architect_model,
                temperature=settings.ai_architect_temperature,
            )
        except Exception as exc:
            llm_error = str(exc)[:200]
            content = None
    if not content:
        engine = "heuristic"
        content = _fallback_content(request_text)

    c = content["campaign"]
    w = content["world"]
    model_id = model_row.id if model_row else None

    # ---------- Сохранение в PostgreSQL ----------
    user = owner if owner is not None else await _demo_user(session)

    world = World(
        name=w.get("name", "Неизвестный мир"),
        description=w.get("description"),
        history=w.get("history"),
        generated_by=model_id,
    )
    session.add(world)
    await session.flush()

    campaign = Campaign(
        name=c.get("name", "Новая кампания"),
        description=c.get("description"),
        status="in_progress",
        user_id=user.id,
        world_id=world.id,
    )
    session.add(campaign)
    await session.flush()

    locations = [
        Location(
            name=l.get("name", "Локация"),
            description=l.get("description"),
            world_id=world.id,
            generated_by=model_id,
        )
        for l in content.get("locations", [])
    ]
    session.add_all(locations)
    await session.flush()  # чтобы у локаций появились id для привязки НПС

    # ---------- НПС этого мира (чтобы диалог вели свои жители, а не чужаки) ----------
    npc_rows: list[NPC] = []
    for i, n in enumerate(content.get("npcs", [])[:4]):
        try:
            hostility_enum = Hostility(str(n.get("hostility", "neutral")).lower())
        except ValueError:
            hostility_enum = Hostility.neutral
        char_id = uuid.uuid4()
        session.add(Character(id=char_id, name=n.get("name") or f"Житель {i + 1}"))
        npc_rows.append(
            NPC(
                id=char_id,
                tag=f"npc_{uuid.uuid4().hex[:8]}",
                description=n.get("description"),
                needs=n.get("needs"),
                hostility=hostility_enum,
                location_id=locations[i % len(locations)].id if locations else None,
                generated_by=model_id,
            )
        )
    if npc_rows:
        session.add_all(npc_rows)

    quests = [
        Quest(
            title=q.get("title", "Квест"),
            description=q.get("description"),
            world_id=world.id,
            model_id=model_id,
        )
        for q in content.get("quests", [])
    ]
    session.add_all(quests)

    await session.commit()

    return {
        "engine": engine,
        "llm_error": llm_error,
        "campaign_id": str(campaign.id),
        "campaign_name": campaign.name,
        "world_id": str(world.id),
        "world_name": world.name,
        "locations_created": len(locations),
        "quests_created": len(quests),
        "npcs_created": len(npc_rows),
    }