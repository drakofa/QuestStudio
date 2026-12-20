"""Персонажи игрока: создание, лист, редактирование, инвентарь (Задание 5).

Базовые поля (имя/уровень/hp) живут в таблице characters, профиль —
в player_characters со ссылкой на тот же id (логическое наследование).
"""
import uuid

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Character,
    CharacterSpell,
    Class_,
    Holder,
    Item,
    PlayerCharacter,
    Race,
    Specifications,
    Spell,
    User,
)
from app.services.dice import ability_modifier

# Рекомендованные стартовые характеристики по классам (D&D-стиль)
DEFAULT_STATS: dict[str, dict[str, int]] = {
    "Воин":       {"strength": 16, "dexterity": 12, "constitution": 14, "intelligence": 8,  "wisdom": 10, "charisma": 10},
    "Волшебник":  {"strength": 8,  "dexterity": 12, "constitution": 13, "intelligence": 16, "wisdom": 10, "charisma": 12},
    "Плут":       {"strength": 10, "dexterity": 16, "constitution": 12, "intelligence": 12, "wisdom": 10, "charisma": 12},
    "Жрец":       {"strength": 12, "dexterity": 10, "constitution": 14, "intelligence": 10, "wisdom": 16, "charisma": 12},
}

# Стартовый набор снаряжения по классам
STARTER_KITS: dict[str, list[str]] = {
    "Воин":      ["Длинный меч", "Фонарь", "Рационы (3 дня)"],
    "Волшебник": ["Кинжал", "Посох", "Книга заклинаний", "Зелье лечения"],
    "Плут":      ["Кинжал", "Инструменты вора", "Фонарь"],
    "Жрец":      ["Молот", "Священный символ", "Аптечка"],
}


async def _get_class(session: AsyncSession, name: str) -> Class_:
    cls = (
        await session.execute(select(Class_).where(Class_.name == name))
    ).scalar_one_or_none()
    if cls is None:
        raise HTTPException(status_code=422, detail=f"Класс «{name}» не найден")
    return cls


async def create_character(
    session: AsyncSession,
    *,
    user: User,
    name: str,
    class_name: str,
    race_name: str | None,
    stats: dict[str, int] | None,
    spell_names: list[str],
    campaign_id: uuid.UUID | None,
) -> dict:
    """Создать персонажа: базовая запись + профиль + характеристики + стартовый набор."""
    cls = await _get_class(session, class_name)

    race_id = None
    if race_name:
        race = (
            await session.execute(select(Race).where(Race.name == race_name))
        ).scalar_one_or_none()
        if race is None:
            raise HTTPException(status_code=422, detail=f"Раса «{race_name}» не найдена")
        race_id = race.id

    final_stats = dict(DEFAULT_STATS.get(class_name) or {})
    if stats:
        final_stats.update({k: v for k, v in stats.items() if v})
    final_stats = {
        key: final_stats.get(key, 10)
        for key in ("strength", "dexterity", "constitution", "intelligence", "wisdom", "charisma")
    }

    char_id = uuid.uuid4()
    hp = 10 + ability_modifier(final_stats["constitution"])

    base = Character(id=char_id, name=name, level=1, experience=0, hp=hp)
    session.add(base)
    session.add(
        PlayerCharacter(
            id=char_id,
            user_id=user.id,
            class_id=cls.id,
            race_id=race_id,
            campaign_id=campaign_id,
        )
    )
    session.add(Specifications(character_id=char_id, **final_stats))

    # ---------- Заклинания (только разрешённые классу) ----------
    if spell_names:
        spells = (
            await session.execute(select(Spell).where(Spell.name.in_(spell_names)))
        ).scalars().all()
        missing = set(spell_names) - {s.name for s in spells}
        if missing:
            raise HTTPException(status_code=422, detail=f"Неизвестные заклинания: {missing}")
        for s in spells:
            if s.allowed_classes is not None and class_name not in s.allowed_classes:
                raise HTTPException(
                    status_code=422,
                    detail=f"Заклинание «{s.name}» недоступно классу «{class_name}»",
                )
        session.add_all([CharacterSpell(character_id=char_id, spell_id=s.id) for s in spells])

    # ---------- Стартовый набор ----------
    kit_names = STARTER_KITS.get(class_name, [])
    kit_items = (
        await session.execute(select(Item).where(Item.name.in_(kit_names)))
    ).scalars().all() if kit_names else []
    session.add_all(
        [Holder(item_id=i.id, type="inventory", character_id=char_id) for i in kit_items]
    )

    await session.commit()
    return {"id": str(char_id), "name": name, "class": class_name, "hp": hp}


async def build_sheet(session: AsyncSession, pc: PlayerCharacter) -> dict:
    """Полный лист персонажа: база, характеристики, заклинания, инвентарь."""
    base = pc.character
    specs = (
        await session.execute(
            select(Specifications).where(Specifications.character_id == pc.id)
        )
    ).scalar_one_or_none()

    class_name = race_name = None
    if pc.class_id:
        class_name = (
            await session.execute(select(Class_.name).where(Class_.id == pc.class_id))
        ).scalar_one_or_none()
    if pc.race_id:
        race_name = (
            await session.execute(select(Race.name).where(Race.id == pc.race_id))
        ).scalar_one_or_none()

    stat_map: dict[str, int] = {}
    modifiers: dict[str, int] = {}
    if specs is not None:
        for key in ("strength", "dexterity", "constitution", "intelligence", "wisdom", "charisma"):
            value = getattr(specs, key)
            stat_map[key] = value
            modifiers[key] = ability_modifier(value)

    spell_rows = (
        await session.execute(
            select(Spell)
            .join(CharacterSpell, CharacterSpell.spell_id == Spell.id)
            .where(CharacterSpell.character_id == pc.id)
            .order_by(Spell.level, Spell.name)
        )
    ).scalars().all()

    inv_rows = (
        await session.execute(
            select(Holder, Item)
            .join(Item, Holder.item_id == Item.id)
            .where(Holder.character_id == pc.id)
        )
    ).all()

    return {
        "id": str(pc.id),
        "name": base.name if base else None,
        "level": base.level if base else 1,
        "hp": base.hp if base else 0,
        "experience": base.experience if base else 0,
        "class": class_name,
        "race": race_name,
        "campaign_id": str(pc.campaign_id) if pc.campaign_id else None,
        "stats": stat_map,
        "modifiers": modifiers,
        "spells": [
            {"name": s.name, "level": s.level, "school": s.school, "description": s.description}
            for s in spell_rows
        ],
        "inventory": [
            {"holder_id": str(h.id), "name": i.name, "description": i.description,
             "weight": float(i.weight)}
            for h, i in inv_rows
        ],
    }


async def _owned_pc(session: AsyncSession, char_id: uuid.UUID, user: User) -> PlayerCharacter:
    pc = (
        await session.execute(
            select(PlayerCharacter).where(
                PlayerCharacter.id == char_id, PlayerCharacter.user_id == user.id
            )
        )
    ).scalar_one_or_none()
    if pc is None:
        raise HTTPException(status_code=404, detail="Персонаж не найден")
    return pc


async def apply_edits(
    session: AsyncSession,
    pc: PlayerCharacter,
    *,
    name: str | None = None,
    hp: int | None = None,
    stats: dict[str, int] | None = None,
    spell_names: list[str] | None = None,
    class_name: str | None = None,
) -> dict:
    """Редактирование существующего персонажа (из чата/кампании)."""
    if pc.character is not None:
        if name:
            pc.character.name = name
        if hp is not None:
            pc.character.hp = hp

    if class_name:
        cls = await _get_class(session, class_name)
        pc.class_id = cls.id

    if stats:
        specs = (
            await session.execute(
                select(Specifications).where(Specifications.character_id == pc.id)
            )
        ).scalar_one_or_none()
        if specs is not None:
            for key, value in stats.items():
                if hasattr(specs, key) and value:
                    setattr(specs, key, value)

    if spell_names is not None:
        old_rows = (
            await session.execute(
                select(CharacterSpell).where(CharacterSpell.character_id == pc.id)
            )
        ).scalars().all()
        for row in old_rows:
            await session.delete(row)
        await session.flush()

        allowed_class: str | None = None
        if pc.class_id:
            allowed_class = (
                await session.execute(select(Class_.name).where(Class_.id == pc.class_id))
            ).scalar_one_or_none()

        spells = (
            await session.execute(select(Spell).where(Spell.name.in_(spell_names)))
        ).scalars().all() if spell_names else []
        missing = set(spell_names) - {s.name for s in spells}
        if missing:
            raise HTTPException(status_code=422, detail=f"Неизвестные заклинания: {missing}")
        for s in spells:
            if s.allowed_classes is not None and (allowed_class is None or allowed_class not in s.allowed_classes):
                raise HTTPException(
                    status_code=422, detail=f"Заклинание «{s.name}» недоступно классу"
                )
        session.add_all([CharacterSpell(character_id=pc.id, spell_id=s.id) for s in spells])

    await session.commit()
    return await build_sheet(session, pc)


async def grant_item(session: AsyncSession, pc: PlayerCharacter, item_name: str) -> dict:
    """Выдать предмет в инвентарь; неизвестный создаётся как самодельный."""
    item = (
        await session.execute(select(Item).where(Item.name == item_name))
    ).scalar_one_or_none()
    if item is None:
        item = Item(name=item_name, description="Предмет, найденный в приключении.", weight=0.5)
        session.add(item)
        await session.flush()
    holder = Holder(item_id=item.id, type="inventory", character_id=pc.id)
    session.add(holder)
    await session.commit()
    return {"holder_id": str(holder.id), "item": item.name}


async def remove_item(session: AsyncSession, pc: PlayerCharacter, holder_id: uuid.UUID) -> None:
    holder = (
        await session.execute(
            select(Holder).where(Holder.id == holder_id, Holder.character_id == pc.id)
        )
    ).scalar_one_or_none()
    if holder is None:
        raise HTTPException(status_code=404, detail="Предмет не найден в инвентаре")
    await session.delete(holder)
    await session.commit()