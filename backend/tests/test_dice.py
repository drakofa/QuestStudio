"""Быстрая проверка скрипта кубиков (запуск: python tests/test_dice.py)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.dice import ability_modifier, roll_d20  # noqa: E402


def main() -> None:
    # Формула модификатора D&D 5e
    assert ability_modifier(10) == 0
    assert ability_modifier(16) == 3
    assert ability_modifier(8) == -1
    assert ability_modifier(18) == 4
    print("OK: формула модификатора")

    # Диапазон и сложение с модификатором
    for _ in range(1000):
        r = roll_d20(modifier=3)
        assert 1 <= r.roll <= 20
        assert r.total == r.roll + 3
    print("OK: диапазон 1..20 и сумма с модификатором")

    # Случайность: за 500 бросков должно выпасть > 15 разных значений
    values = {roll_d20().roll for _ in range(500)}
    assert len(values) > 15
    print(f"OK: случайность ({len(values)} уникальных значений)")

    # Преимущество / помеха
    adv_total = max(roll_d20(advantage=True).roll for _ in range(200))
    dis_total = min(roll_d20(disadvantage=True).roll for _ in range(200))
    assert adv_total >= dis_total
    print("OK: преимущество/помеха")

    # Взаимоисключение
    try:
        roll_d20(advantage=True, disadvantage=True)
        raise AssertionError("ожидалась ошибка")
    except ValueError:
        pass
    print("OK: advantage+disadvantage запрещены")

    print("\nПример ответа:", roll_d20(modifier=3).to_dict()["description"])
    print("\nВСЕ ТЕСТЫ ПРОЙДЕНЫ ✅")


if __name__ == "__main__":
    main()