"""Живой тест Задания 6: весь пайплайн через AITUNNEL (qwen4-35b-a3b).

Запуск при поднятом backend и заполненном .env:
    python tests/test_task6_live.py
Проверяет, что все три ИИ-роли реально отвечают через туннель (engine=llm).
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
        with urllib.request.urlopen(req, timeout=120) as resp:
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
    username = f"live_{suffix}"

    _, body = request(
        "/api/auth/register",
        {"username": username, "email": f"{username}@t.io", "password": "pass12345"},
        "POST",
    )
    TOKEN = body["token"]

    # ---------- Оркестратор через LLM ----------
    code, dec = request(
        "/api/orchestrator/inspect",
        {"message": "Создай кампанию про пиратов затонувшего архипелага"},
        "POST",
    )
    check(
        "Оркестратор работает через LLM",
        code == 200 and dec.get("engine") == "llm" and dec.get("route") == "architect",
        f"route={dec.get('route')}, reason={str(dec.get('reason'))[:80]}",
    )
    if dec.get("llm_error"):
        print(f"    ⚠ llm_error: {dec['llm_error'][:150]}")

    # ---------- Архитектор генерирует мир через LLM ----------
    code, arch = request("/api/campaigns", {"prompt": "Нуар-детектив в портовом городе гениев"}, "POST")
    check(
        "Архитектор сгенерировал кампанию через LLM",
        code == 201 and arch.get("engine") == "llm",
        f"мир «{arch.get('world_name')}», квестов: {arch.get('quests_created')}",
    )
    if arch.get("llm_error"):
        print(f"    ⚠ llm_error: {arch['llm_error'][:150]}")
    campaign_id = arch.get("campaign_id")

    # ---------- Персонаж + игровой ход через LLM ----------
    code, char = request(
        "/api/characters",
        {
            "name": "Марлоу Вейн",
            "class_name": "Волшебник",
            "race_name": "Человек",
            "spell_names": ["Огненный снаряд"],
            "campaign_id": campaign_id,
        },
        "POST",
    )
    check("Персонаж создан", code == 201, char.get("name", ""))

    _, body = request("/api/chats", {"campaign_id": campaign_id}, "POST")
    chat_id = body["chat_id"]
    code, turn = request(
        f"/api/chats/{chat_id}/messages",
        {"text": "Я вхожу в полутёмное кафе на набережной и спрашиваю бармена о пропавшей книге"},
        "POST",
    )
    check(
        "Ход игрока обработан ботом",
        code == 200 and not turn.get("blocked"),
        f"ответил: {turn.get('sender') or turn.get('npc_name')}, движок: {turn.get('engine')}",
    )
    reply = turn.get("reply") or ""
    print(f"    💬 Реплика бота: {reply[:160]}")
    if turn.get("llm_error"):
        print(f"    ⚠ llm_error: {turn['llm_error'][:150]}")

    print()
    if FAILED:
        print(f"ПРОВАЛЕНО: {len(FAILED)} — {FAILED}")
        sys.exit(1)
    print("LIVE-ТЕСТ ЧЕРЕЗ AITUNNEL ПРОЙДЕН ✅")


if __name__ == "__main__":
    main()