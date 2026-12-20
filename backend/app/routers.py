"""REST API маршруты бизнес-логики (Задание 3).

POST /api/chat          — сообщение проходит через Оркестратора,
                          затем обрабатывается НПС или Архитектором
POST /api/architect     — прямая генерация кампании/мира/квестов
POST /api/npc/{tag}/say — реплика конкретному НПС (отыгрыш роли)
POST /api/dice/roll     — бросок k20 скриптом (без ИИ) + модификаторы
"""
import uuid
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_session
from app.llm import llm
from app.models import Specifications, PlayerCharacter
from app.services import architect, dice, npc, orchestrator

router = APIRouter(prefix="/api", tags=["business"])


# ------------------------- схемы запросов -------------------------

class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    npc_tag: str | None = None                      # кого играть (по умолчанию ranger_old)
    chat_id: uuid.UUID | None = None


class ArchitectIn(BaseModel):
    request: str = Field(
        default="Эпичное фэнтези-приключение в забытом королевстве",
        max_length=2000,
    )


class NpcSayIn(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    chat_id: uuid.UUID | None = None


class DiceIn(BaseModel):
    character_id: uuid.UUID | None = None           # персонаж игрока из БД
    ability: Literal[
        "strength", "dexterity", "constitution",
        "intelligence", "wisdom", "charisma",
    ] | None = None                                  # чей модификатор добавлять
    advantage: bool = False
    disadvantage: bool = False


# ------------------------- эндпоинты -------------------------

@router.post("/chat")
async def chat(body: ChatIn, session: AsyncSession = Depends(get_session)) -> dict:
    """Конвейер: Оркестратор (безопасность + маршрут) -> НПС или Архитектор."""
    decision = await orchestrator.process_message(body.message)

    if not decision.safe:
        return {"blocked": True, "orchestrator": decision.to_dict()}

    if decision.route == "architect":
        result = await architect.generate_campaign(session, body.message)
        return {"blocked": False, "orchestrator": decision.to_dict(), "architect": result}

    tag = body.npc_tag or "ranger_old"
    try:
        result = await npc.speak(session, tag, body.message, body.chat_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"blocked": False, "orchestrator": decision.to_dict(), "npc": result}


@router.post("/architect")
async def create_campaign(body: ArchitectIn, session: AsyncSession = Depends(get_session)) -> dict:
    result = await architect.generate_campaign(session, body.request)
    return {"architect": result}


@router.post("/npc/{tag}/say")
async def talk_to_npc(
    tag: str, body: NpcSayIn, session: AsyncSession = Depends(get_session)
) -> dict:
    try:
        result = await npc.speak(session, tag, body.message, body.chat_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"npc": result}


@router.post("/dice/roll")
async def roll_dice(body: DiceIn, session: AsyncSession = Depends(get_session)) -> dict:
    """Бросок k20 ЧИСТЫМ СКРИПТОМ (без нейросети): random 1..20 + модификатор."""
    modifier = 0
    ability_name: str | None = None

    if body.character_id is not None:
        # Модификатор берётся из характеристик персонажа (Specifications)
        row = (
            await session.execute(
                select(Specifications)
                .join(
                    PlayerCharacter,
                    Specifications.character_id == PlayerCharacter.id,
                )
                .where(PlayerCharacter.id == body.character_id)
            )
        ).scalar_one_or_none()
        if row is None:
            raise HTTPException(status_code=404, detail="Персонаж не найден")
        if body.ability is not None:
            ability_name = body.ability
            modifier = dice.ability_modifier(getattr(row, body.ability))

    result = dice.roll_d20(
        modifier=modifier,
        advantage=body.advantage,
        disadvantage=body.disadvantage,
    )
    return {"engine": "script", "ability_used": ability_name, **result.to_dict()}


# ------------------------- диагностика ИИ -------------------------

class AiPingIn(BaseModel):
    message: str = Field(default="Напиши одно слово: готов", max_length=500)


@router.get("/ai/status")
async def ai_status() -> dict:
    """Текущее состояние ИИ-подключения (модели, базовый URL, режим)."""
    return {
        "llm_available": llm.available,
        "mode": "LLM" if llm.available else "heuristic (без ключа API)",
        "base_url": settings.ai_base_url or "https://api.openai.com/v1 (по умолчанию)",
        "roles": {
            "orchestrator": {
                "model": settings.ai_orchestrator_model,
                "temperature": settings.ai_orchestrator_temperature,
            },
            "architect": {
                "model": settings.ai_architect_model,
                "temperature": settings.ai_architect_temperature,
            },
            "npc": {
                "model": settings.ai_npc_model,
                "temperature": settings.ai_npc_temperature,
            },
        },
    }


@router.post("/ai/ping")
async def ai_ping(body: AiPingIn) -> dict:
    """Живая проверка связи с LLM через туннель/провайдер."""
    if not llm.available:
        raise HTTPException(
            status_code=503,
            detail="AI_API_KEY не настроен — проверьте файл .env и перезапустите backend",
        )
    try:
        reply = await llm.complete(
            system="Ты тестовый эндпоинт QuestStudio. Ответь коротко.",
            user=body.message,
            model=settings.ai_orchestrator_model,
            temperature=0.0,
            max_tokens=100,
        )
        return {"ok": True, "reply": reply, "model": settings.ai_orchestrator_model}
    except Exception as exc:
        return {"ok": False, "error": str(exc)[:300]}