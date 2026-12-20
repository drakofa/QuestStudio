"""Бросок кубика — детерминированный скрипт БЕЗ участия нейросети (Задание 3).

Правило D&D 5e: игрок бросает k20 (случайное целое 1..20),
к результату прибавляется модификатор характеристики персонажа.
Модификатор = floor((значение характеристики - 10) / 2).
Натуральная 20 — критический успех, натуральная 1 — критический провал.
"""
import math
import random
from dataclasses import dataclass

DICE_SIDES = 20  # d20 — основной кубик D&D


def ability_modifier(score: int) -> int:
    """Формула модификатора D&D 5e из значения характеристики."""
    return math.floor((score - 10) / 2)


@dataclass(slots=True)
class DiceResult:
    roll: int                 # выпавшее значение на k20 (1..20)
    modifier: int             # модификатор персонажа
    total: int                # roll + modifier
    critical_success: bool    # натуральная 20
    critical_failure: bool    # натуральная 1
    advantage: bool
    disadvantage: bool

    def to_dict(self) -> dict:
        return {
            "roll": self.roll,
            "modifier": self.modifier,
            "total": self.total,
            "critical_success": self.critical_success,
            "critical_failure": self.critical_failure,
            "advantage": self.advantage,
            "disadvantage": self.disadvantage,
            "description": _describe(self),
        }


def _describe(r: DiceResult) -> str:
    if r.critical_success:
        base = f"КРИТИЧЕСКИЙ УСПЕХ! Выпало 20 (итог {r.total})."
    elif r.critical_failure:
        base = f"КРИТИЧЕСКИЙ ПРОВАЛ! Выпало 1 (итог {r.total})."
    else:
        sign = "+" if r.modifier >= 0 else ""
        base = f"k20: {r.roll} {sign}{r.modifier} = {r.total}"
    if r.advantage and not r.disadvantage:
        base += " (бросок с преимуществом)"
    elif r.disadvantage and not r.advantage:
        base += " (бросок с помехой)"
    return base


def roll_d20(
    modifier: int = 0,
    advantage: bool = False,
    disadvantage: bool = False,
) -> DiceResult:
    """Основная функция броска: случайное 1..20 + модификаторы игрока.

    При преимуществе бросается два кубика и берётся максимум,
    при помехе — минимум. Advantage/disadvantage mutually exclusive.
    """
    if advantage and disadvantage:
        raise ValueError("Преимущество и помеха взаимоисключающие")

    rolls = [random.randint(1, DICE_SIDES)]
    if advantage or disadvantage:
        rolls.append(random.randint(1, DICE_SIDES))

    roll = max(rolls) if advantage else min(rolls) if disadvantage else rolls[0]

    return DiceResult(
        roll=roll,
        modifier=modifier,
        total=roll + modifier,
        critical_success=(not advantage and not disadvantage and roll == DICE_SIDES),
        critical_failure=(not advantage and not disadvantage and roll == 1),
        advantage=advantage,
        disadvantage=disadvantage,
    )