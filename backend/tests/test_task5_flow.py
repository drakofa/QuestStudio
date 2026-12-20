"""E2E-тест Задания 5: создание персонажа, лист, редактирование, инвентарь.

Запуск при поднятом backend: python tests/test_task5_flow.py
"""
import json
import random
import string
import sys
import urllib.error
import urllib.request

# Устойчивость к кодировке консоли Windows (cp866/cp1252 не умеют в эмодзи)
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')

BASE = "http://localhost:8000"
TOKEN: str | None = None
FAILED: list[str] = []


def request(path: str, payload: dict | None = None, method: str = "GET") -> tuple[int, dict]:
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method)
    req.add_header("Content-Type", "application/json; charset=utf-8")
    if TOKEN:
        req.add_header("Authorization", f"Bearer {TOKEN}")
    try:
        with urllib.request.urlopen(req) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8")
        try:
            return exc.code, json.loads(body)
        except json.JSONDecodeError:
            return exc.code, {"raw": body}


def check(name: str, cond: bool, detail: str = "") -> None:
    print(f"[{'OK ' if cond else 'FAIL'}] {name}" + (f" — {detail}" if detail else ""))
    if not cond:
        FAILED.append(name)


def main() -> None:
    global TOKEN
    suffix = "".join(random.choices(string.ascii_lowercase + string.digits, k=6))
    username = f"pc_{suffix}"

    # ---------- Подготовка аккаунта и кампании ----------
    _, body = request("/api/auth/register", {"username": username, "email": f"{username}@t.io", "password": "pass12345"}, "POST")
    TOKEN = body["token"]
    _, body = request("/api/campaigns", {"prompt": "Академия магических искусств в парящих островах"}, "POST")
    campaign_id = body["campaign_id"]
    check("Кампания для теста создана", bool(campaign_id))

    # ---------- Справочники меню создания ----------
    code, opts = request("/api/game/character-options")
    classes = [c["name"] for c in opts.get("classes", [])]
    spells = opts.get("spells", [])
    check(
        "Меню: классы/расы/заклинания",
        code == 200 and len(classes) >= 4 and len(opts.get("races", [])) >= 4 and len(spells) >= 10,
        f"классов={len(classes)}, заклинаний={len(spells)}",
    )
    wizard_spells = [s for s in spells if "Волшебник" in s["allowed_classes"]]
    check("Заклинания Волшебника доступны", len(wizard_spells) >= 5, f"{len(wizard_spells)} шт.")

    # ---------- Создание персонажа-волшебника ----------
    chosen = [s["name"] for s in wizard_spells[:3]]
    code, body = request(
        "/api/characters",
        {
            "name": "Элвен Дальтен",
            "class_name": "Волшебник",
            "race_name": "Эльф",
            "spell_names": chosen,
            "campaign_id": campaign_id,
        },
        "POST",
    )
    pc_id = body.get("id")
    check("Персонаж создан", code == 201 and bool(pc_id), f"hp={body.get('hp')}")

    # ---------- Неправильный выбор заклинания для класса ----------
    code, body = request(
        "/api/characters",
        {"name": "Тестер", "class_name": "Плут", "spell_names": ["Огненный шар"]},
        "POST",
    )
    check("Чужое заклинание отклонено (422)", code == 422, body.get("detail", "")[:60])

    # ---------- Лист персонажа в кампании ----------
    code, body = request(f"/api/campaigns/{campaign_id}/my-character")
    sheet = body.get("character") or {}
    check(
        "Лист: имя/класс/раса/hp",
        code == 200 and sheet.get("name") == "Элвен Дальтен" and sheet.get("class") == "Волшебник"
        and sheet.get("race") == "Эльф" and sheet.get("hp", 0) > 0,
        f"int={sheet.get('stats', {}).get('intelligence')}",
    )
    check("Модификатор ИНТ +3 (16)", sheet.get("modifiers", {}).get("intelligence") == 3)
    known = [s["name"] for s in sheet.get("spells", [])]
    check("Известные заклинания сохранены", set(chosen) <= set(known), str(known))
    starter = [i["name"] for i in sheet.get("inventory", [])]
    check("Стартовый набор волшебника выдан", "Книга заклинаний" in starter, str(starter))

    # ---------- Редактирование ----------
    code, body = request(
        "/api/characters/" + str(pc_id),
        {"name": "Элвен Мудрый", "hp": 14, "stats": {"intelligence": 18}},
        "PATCH",
    )
    check(
        "Редактирование: имя/hp/статы",
        code == 200 and body.get("name") == "Элвен Мудрый" and body.get("hp") == 14
        and body.get("stats", {}).get("intelligence") == 18,
        f"mod int={body.get('modifiers', {}).get('intelligence')}",
    )

    # Добавление заклинания через PATCH
    new_spells = chosen + ["Огненный шар"]
    code, body = request("/api/characters/" + str(pc_id), {"spell_names": new_spells}, "PATCH")
    check(
        "Огненный шар добавлен в свиток",
        code == 200 and any(s["name"] == "Огненный шар" for s in body.get("spells", [])),
    )

    # ---------- Инвентарь ----------
    code, body = request(f"/api/characters/{pc_id}/inventory", {"item_name": "Зелье лечения"}, "POST")
    holder_id = body.get("holder_id")
    check("Предмет добавлен", code == 201 and bool(holder_id))

    code, body = request(f"/api/characters/{pc_id}/sheet")
    names = [i["name"] for i in body.get("inventory", [])]
    check("Инвентарь содержит зелье x2", names.count("Зелье лечения") == 2, str(names))

    code, _ = request(f"/api/characters/{pc_id}/inventory/{holder_id}", method="DELETE")
    check("Предмет выброшен из инвентаря", code == 200)

    print()
    if FAILED:
        print(f"ПРОВАЛЕНО: {len(FAILED)} — {FAILED}")
        sys.exit(1)
    print("ВСЕ E2E-ТЕСТЫ ЗАДАНИЯ 5 ПРОЙДЕНЫ ✅")


if __name__ == "__main__":
    main()