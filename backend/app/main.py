"""QuestStudio — API сервер для ДНД-квестов с ИИ.

Задание 1: базис инфраструктуры — заглушка FastAPI с health-check.
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.routers import router as business_router

app = FastAPI(
    title="QuestStudio API",
    description="D&D квесты с использованием ИИ — дипломный проект",
    version="0.1.0",
)

# Разрешаем запросы с фронтенда (React dev-сервер)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/", tags=["health"])
async def root() -> dict:
    return {"service": "QuestStudio API", "status": "ok"}


@app.get("/health", tags=["health"])
async def health() -> dict:
    return {
        "status": "healthy",
        "database": settings.postgres_db,
        "ai_provider": settings.ai_provider,
        "ai_model": settings.ai_model,
    }


# Бизнес-логика: Оркестратор / Архитектор / НПС / кубики (Задание 3)
app.include_router(business_router)