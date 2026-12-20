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
from app.models import (
    Campaign,
    Chat,
    Message,
    PlayerCharacter,
    Specifications,
    User,
)
from app.services import architect, character as char_service, dice, gameplay, npc, orchestrator
from app.services.auth import (
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)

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


@router.get("/ai/models")
async def ai_models(q: str = "") -> dict:
    """Какие модели доступны через текущий провайдер/туннель (AITUNNEL).

    Параметр q — фильтр по подстроке в id модели (например, ?q=qwen).
    """
    if not llm.available:
        return {"available": False, "models": [], "hint": "Заполните AI_API_KEY в .env"}
    try:
        names = await llm.list_models()
        matched = [n for n in names if q.lower() in n.lower()] if q else names
        return {
            "available": True,
            "models": matched[:100],
            "total": len(matched),
            "query": q,
        }
    except Exception as exc:
        return {"available": False, "models": [], "error": str(exc)[:300]}


class OrchestratorInspectIn(BaseModel):
    message: str = Field(min_length=1, max_length=2000)


@router.post("/orchestrator/inspect")
async def orchestrator_inspect(body: OrchestratorInspectIn) -> dict:
    """Интерфейс взаимодействия с ботом-Оркестратором: безопасен ли
    запрос, кому маршрутизируется (НПС/Архитектор), какой контекст уйдёт дальше.
    Сообщение НЕ выполняется — только анализ решения Оркестратора.
    """
    decision = await orchestrator.process_message(body.message)
    return decision.to_dict()


# ==================== Задание 4: аккаунты, кампании, чат ====================

class RegisterIn(BaseModel):
    username: str = Field(min_length=3, max_length=64, pattern=r"^[\w.-]+$")
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=8, max_length=128)


class LoginIn(BaseModel):
    username: str
    password: str


def _user_out(user: User) -> dict:
    return {"id": str(user.id), "username": user.username, "email": user.email}


@router.post("/auth/register", status_code=201)
async def register(body: RegisterIn, session: AsyncSession = Depends(get_session)) -> dict:
    """Регистрация нового пользователя + сразу выдача JWT-токена."""
    from sqlalchemy.exc import IntegrityError

    existing = (
        await session.execute(
            select(User).where(
                (User.username == body.username) | (User.email == body.email.lower())
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(status_code=409, detail="Имя пользователя или email уже занято")

    user = User(
        username=body.username,
        email=body.email.lower(),
        password=hash_password(body.password),
    )
    session.add(user)
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise HTTPException(status_code=409, detail="Имя пользователя или email уже занято")
    return {"token": create_access_token(user.id), "user": _user_out(user)}


@router.post("/auth/login")
async def login(body: LoginIn, session: AsyncSession = Depends(get_session)) -> dict:
    """Вход по логину/паролю; возвращает JWT-токен."""
    user = (
        await session.execute(select(User).where(User.username == body.username))
    ).scalar_one_or_none()
    if user is None or not verify_password(body.password, user.password):
        raise HTTPException(status_code=401, detail="Неверный логин или пароль")
    return {"token": create_access_token(user.id), "user": _user_out(user)}


@router.get("/auth/me")
async def me(user: User = Depends(get_current_user)) -> dict:
    """Профиль текущего пользователя (проверка валидности токена)."""
    return _user_out(user)


# ------------------------- кампании -------------------------

class CampaignCreateIn(BaseModel):
    prompt: str = Field(
        default="Эпичное фэнтези-приключение в забытом королевстве",
        max_length=2000,
    )


async def _get_owned_campaign(
    campaign_id: uuid.UUID, user: User, session: AsyncSession
) -> Campaign:
    campaign = (
        await session.execute(
            select(Campaign).where(
                Campaign.id == campaign_id,
                Campaign.user_id == user.id,
                Campaign.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if campaign is None:
        raise HTTPException(status_code=404, detail="Кампания не найдена")
    return campaign


@router.post("/campaigns", status_code=201)
async def create_campaign_for_user(
    body: CampaignCreateIn,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    """Создать кампанию через Архитектора от имени вошедшего пользователя."""
    return await architect.generate_campaign(session, body.prompt, owner=user)


@router.get("/campaigns")
async def list_campaigns(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    rows = (
        await session.execute(
            select(Campaign)
            .where(Campaign.user_id == user.id, Campaign.deleted_at.is_(None))
            .order_by(Campaign.created_at.desc())
        )
    ).scalars().all()
    return {
        "items": [
            {
                "id": str(c.id),
                "name": c.name,
                "description": c.description,
                "status": getattr(c.status, "value", c.status),
                "created_at": c.created_at.isoformat(),
            }
            for c in rows
        ]
    }


@router.get("/campaigns/{campaign_id}")
async def campaign_details(
    campaign_id: uuid.UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    """Карточка кампании: мир, локации, квесты, жители."""
    from app.models import Character, Location, NPC, Quest, World

    campaign = await _get_owned_campaign(campaign_id, user, session)
    world = None
    locations: list = []
    quests: list = []
    npcs: list = []
    if campaign.world_id is not None:
        world = (
            await session.execute(select(World).where(World.id == campaign.world_id))
        ).scalar_one_or_none()
        locations = (
            await session.execute(
                select(Location).where(Location.world_id == campaign.world_id)
            )
        ).scalars().all()
        quests = (
            await session.execute(select(Quest).where(Quest.world_id == campaign.world_id))
        ).scalars().all()
        npc_rows = (
            await session.execute(
                select(NPC).where(NPC.location_id.in_([l.id for l in locations]))
            )
        ).scalars().all()
        if npc_rows:
            names = dict(
                (
                    await session.execute(
                        select(Character.id, Character.name).where(
                            Character.id.in_([n.id for n in npc_rows])
                        )
                    )
                ).all()
            )
            npcs = [
                {
                    "tag": n.tag,
                    "name": names.get(n.id, "???"),
                    "description": n.description,
                    "hostility": getattr(n.hostility, "value", n.hostility),
                }
                for n in npc_rows
            ]
    return {
        "id": str(campaign.id),
        "name": campaign.name,
        "description": campaign.description,
        "status": getattr(campaign.status, "value", campaign.status),
        "world": {"name": world.name, "history": world.history} if world else None,
        "locations": [{"name": l.name, "description": l.description} for l in locations],
        "quests": [
            {"title": q.title, "description": q.description,
             "status": getattr(q.status, "value", q.status)}
            for q in quests
        ],
        "npcs": npcs,
    }


# ------------------------- игровой чат -------------------------

class ChatOpenIn(BaseModel):
    campaign_id: uuid.UUID


class ChatMessageIn(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


async def _get_owned_chat(
    chat_id: uuid.UUID, user: User, session: AsyncSession
) -> tuple[Chat, Campaign]:
    chat = (
        await session.execute(select(Chat).where(Chat.id == chat_id))
    ).scalar_one_or_none()
    if chat is None or chat.campaign_id is None:
        raise HTTPException(status_code=404, detail="Чат не найден")
    campaign = await _get_owned_campaign(chat.campaign_id, user, session)
    return chat, campaign


@router.post("/chats", status_code=201)
async def open_chat(
    body: ChatOpenIn,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    """Открыть игровой чат внутри своей кампании.

    Идемпотентно (Задание 7): если чат для кампании уже есть — возвращаем
    существующий, а не создаём новый. Раньше каждый вход рождал пустой чат,
    и история диалога «пропадала» при уходе с экрана.
    """
    await _get_owned_campaign(body.campaign_id, user, session)
    existing = (
        await session.execute(
            select(Chat).where(Chat.campaign_id == body.campaign_id)
        )
    ).scalars().first()
    if existing is not None:
        return {"chat_id": str(existing.id), "reused": True}
    chat = Chat(campaign_id=body.campaign_id)
    session.add(chat)
    await session.commit()
    return {"chat_id": str(chat.id), "reused": False}


@router.get("/chats/{chat_id}/messages")
async def chat_history(
    chat_id: uuid.UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    chat, _ = await _get_owned_chat(chat_id, user, session)
    rows = (
        await session.execute(
            select(Message)
            .where(Message.chat_id == chat.id)
            .order_by(Message.created_at)
        )
    ).scalars().all()
    return {
        "items": [
            {
                "id": str(m.id),
                "sender": m.sender,
                "text": m.text,
                "created_at": m.created_at.isoformat(),
            }
            for m in rows
        ]
    }


@router.post("/chats/{chat_id}/messages")
async def send_chat_message(
    chat_id: uuid.UUID,
    body: ChatMessageIn,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    """Ход игрока: оркестратор решает, кто отвечает — НПС или Мастер игры."""
    chat, campaign = await _get_owned_chat(chat_id, user, session)
    turn = await gameplay.chat_turn(session, chat, campaign, body.text, user.username)
    return turn


# ==================== Задание 5: персонажи ====================

class CharacterCreateIn(BaseModel):
    name: str = Field(min_length=2, max_length=128)
    class_name: str
    race_name: str | None = None
    stats: dict[str, int] | None = None            # переопределение характеристик
    spell_names: list[str] = []                    # выбор заклинаний (магические классы)
    campaign_id: uuid.UUID | None = None           # привязка к кампании


class CharacterEditIn(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=128)
    hp: int | None = Field(default=None, ge=0, le=999)
    class_name: str | None = None
    stats: dict[str, int] | None = None
    spell_names: list[str] | None = None


@router.get("/game/character-options")
async def character_options(
    session: AsyncSession = Depends(get_session),
) -> dict:
    """Меню создания персонажа: классы, расы и справочник заклинаний."""
    from app.models import Class_, Race, Spell
    from app.services.character import DEFAULT_STATS

    cls_rows = (await session.execute(select(Class_))).scalars().all()
    race_rows = (await session.execute(select(Race))).scalars().all()
    spell_rows = (
        await session.execute(select(Spell).order_by(Spell.level, Spell.name))
    ).scalars().all()

    return {
        "classes": [
            {"name": c.name, "description": c.description,
             "default_stats": DEFAULT_STATS.get(c.name, {})}
            for c in cls_rows
        ],
        "races": [{"name": r.name, "description": r.description} for r in race_rows],
        "spells": [
            {"name": s.name, "level": s.level, "school": s.school,
             "description": s.description, "allowed_classes": s.allowed_classes or []}
            for s in spell_rows
        ],
    }


@router.post("/characters", status_code=201)
async def create_character_endpoint(
    body: CharacterCreateIn,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    """Создать персонажа при создании кампании (класс/раса/статы/заклинания)."""
    if body.campaign_id is not None:
        await _get_owned_campaign(body.campaign_id, user, session)
    result = await char_service.create_character(
        session,
        user=user,
        name=body.name,
        class_name=body.class_name,
        race_name=body.race_name,
        stats=body.stats,
        spell_names=body.spell_names,
        campaign_id=body.campaign_id,
    )
    return result


async def _load_my_character(
    campaign_id: uuid.UUID, user: User, session: AsyncSession
) -> PlayerCharacter | None:
    return (
        await session.execute(
            select(PlayerCharacter).where(
                PlayerCharacter.user_id == user.id,
                PlayerCharacter.campaign_id == campaign_id,
            )
        )
    ).scalars().first()


@router.get("/campaigns/{campaign_id}/my-character")
async def my_character_in_campaign(
    campaign_id: uuid.UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    """Лист моего персонажа в рамках кампании (или null, если ещё не создан)."""
    await _get_owned_campaign(campaign_id, user, session)
    pc = await _load_my_character(campaign_id, user, session)
    if pc is None:
        return {"character": None}
    return {"character": await char_service.build_sheet(session, pc)}


@router.get("/characters/{char_id}/sheet")
async def character_sheet(
    char_id: uuid.UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    pc = await char_service._owned_pc(session, char_id, user)
    return await char_service.build_sheet(session, pc)


@router.patch("/characters/{char_id}")
async def edit_character(
    char_id: uuid.UUID,
    body: CharacterEditIn,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    """Редактирование персонажа (имя, hp, характеристики, заклинания, класс)."""
    pc = await char_service._owned_pc(session, char_id, user)
    return await char_service.apply_edits(
        session,
        pc,
        name=body.name,
        hp=body.hp,
        stats=body.stats,
        spell_names=body.spell_names,
        class_name=body.class_name,
    )


class ItemGrantIn(BaseModel):
    item_name: str = Field(min_length=1, max_length=128)


@router.post("/characters/{char_id}/inventory", status_code=201)
async def give_item(
    char_id: uuid.UUID,
    body: ItemGrantIn,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    """Положить предмет в инвентарь персонажа."""
    pc = await char_service._owned_pc(session, char_id, user)
    return await char_service.grant_item(session, pc, body.item_name.strip())


@router.delete("/characters/{char_id}/inventory/{holder_id}")
async def take_item(
    char_id: uuid.UUID,
    holder_id: uuid.UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    """Выбросить предмет из инвентаря."""
    pc = await char_service._owned_pc(session, char_id, user)
    await char_service.remove_item(session, pc, holder_id)
    return {"ok": True}