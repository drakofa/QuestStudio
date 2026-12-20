"""E2E-тест Задания 7: persistчата + свои НПС у каждой кампании.

Баги, которые проверяем:
  1. Чат «пропадал» при уходе с экрана — POST /api/chats создавал новый чат.
     Теперь эндпоинт идемпотентен: повторный вход возвращает тот же чат
     и его историю.
  2. Диалог везде начинал один и тот же персонаж (Гаррен) — он был
     единственным НПС в БД. Теперь Архитектор генерирует жителей мира,
     а выбор НПС случайный среди кандидатов кампании.

Запуск при поднятом backend: python tests/test_task7_flow.py
"""
import json
import random
import string
import sys
import urllib.error
import urllib.request

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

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
        with urllib.request.urlopen(req, timeout=180) as resp:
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
    username = f"t7_{suffix}"

    _, body = request(
        "/api/auth/register",
        {"username": username, "email": f"{username}@t.io", "password": "pass12345"},
        "POST",
    )
    TOKEN = body["token"]

    # ---------- Кампания со своими жителями ----------
    _, arch = request(
        "/api/campaigns", {"prompt": "Портовый город контрабандистов под крылом вулкана"}, "POST"
    )
    campaign_id = arch["campaign_id"]
    check(
        "Архитектор создал НПС мира",
        arch.get("npcs_created", 0) >= 1,
        f"npcs_created={arch.get('npcs_created')}",
    )

    _, details = request(f"/api/campaigns/{campaign_id}")
    npc_names = [n["name"] for n in details.get("npcs", [])]
    check(
        "Вdetails карточки видны жители",
        len(npc_names) >= 1 and "Гаррен Старый" not in npc_names,
        str(npc_names),
    )

    # ---------- Персистентность чата («уйти и вернуться») ----------
    _, chat1 = request("/api/chats", {"campaign_id": campaign_id}, "POST")
    check("Первый вход: чат создан", bool(chat1.get("chat_id")), f"reused={chat1.get('reused')}")

    _, turn = request(
        f"/api/chats/{chat1['chat_id']}/messages",
        {"text": "Местный, скажи: что известно о ночных грузах в порту?"},
        "POST",
    )
    sender_first = turn.get("sender") or turn.get("npc_name")
    check("Ход игрока обработан", not turn.get("blocked") and bool(turn.get("reply")), f"ответил: {sender_first}")

    # «Уходим» и возвращаемся: тот же чат, история на месте
    _, chat2 = request("/api/chats", {"campaign_id": campaign_id}, "POST")
    check(
        "Повторный вход: тот же чат (reused)",
        chat2.get("chat_id") == chat1["chat_id"] and chat2.get("reused") is True,
    )

    _, history = request(f"/api/chats/{chat1['chat_id']}/messages")
    msgs = history.get("items", [])
    check("История переживает уход с экрана", len(msgs) >= 2, f"сообщений: {len(msgs)}")

    # ---------- Разные НПС в разных кампаниях ----------
    senders: set[str] = set()
    for i in range(4):
        _, t = request(
            f"/api/chats/{chat1['chat_id']}/messages",
            {"text": f"Спрашиваю тебя, местный житель номер {i}: расскажи о городе"},
            "POST",
        )
        s = t.get("sender") or t.get("npc_name")
        if s:
            senders.add(s)
    allowed = set(npc_names) | {"Мастер игры"}
    check(
        "Отвечают жители этой кампании (не Гаррен из прошлого)",
        bool(senders) and senders <= allowed,
        f"отвечали: {sorted(senders)}",
    )

    print()
    if FAILED:
        print(f"ПРОВАЛЕНО: {len(FAILED)} — {FAILED}")
        sys.exit(1)
    print("ВСЕ E2E-ТЕСТЫ ЗАДАНИЯ 7 ПРОЙДЕНЫ ✅")


if __name__ == "__main__":
    main()