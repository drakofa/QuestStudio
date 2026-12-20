# QuestStudio — D&D квесты с ИИ 🎲🤖

Дипломный проект: генерация Dungeons & Dragons контента (квесты, NPC, описания локаций) с помощью искусственного интеллекта.

## Стек технологий

| Слой | Технологии |
|---|---|
| Frontend | React, TypeScript, HTML, CSS, Tailwind CSS (Vite) |
| Backend | Python 3.12, FastAPI, SQLAlchemy, asyncpg |
| БД | PostgreSQL 16, pgAdmin 4 |
| Инфраструктура | Docker, Docker Compose, Git |

## Структура проекта

```
QuestStudio/
├── docker-compose.yml      # PostgreSQL + pgAdmin + backend
├── .env                    # реальная конфигурация (в gitignore!)
├── .env.example            # шаблон конфигурации
├── secrets/                # пароли (в gitignore, НЕ коммитить!)
│   └── passwords.txt
├── backend/                # Python (FastAPI)
│   ├── app/
│   │   ├── main.py         # точка входа API
│   │   └── config.py       # настройки из .env
│   ├── db/init.sql         # начальная схема БД
│   ├── requirements.txt
│   └── Dockerfile
└── frontend/               # React + TypeScript + Tailwind
```

## Быстрый старт

### 1. Клонирование и настройка окружения
```bash
git clone <repo-url>
cd QuestStudio
copy .env.example .env    # заполните пароли (или оставьте dev-значения)
```

### 2. Запуск инфраструктуры (БД + pgAdmin + backend)
```bash
docker compose up -d --build
```

### 3. Доступы
| Сервис | Адрес | Логин / Пароль |
|---|---|---|
| pgAdmin | http://localhost:5050 | см. `secrets/passwords.txt` |
| PostgreSQL | localhost:5432 | см. `secrets/passwords.txt` |
| API + Swagger | http://localhost:8000/docs | — |

### 4. Подключение БД в pgAdmin
При первом входе в pgAdmin → *Add New Server*:
- **Name:** QuestStudio DB
- **Host:** `db` (имя сервиса внутри docker-сети, НЕ localhost)
- **Port:** 5432
- **Database:** queststudio
- **Username / Password:** из `.env`

### 5. Frontend (отдельная папка)
```bash
cd frontend
npm install
npm run dev    # http://localhost:5173
```

## Безопасность
Файл `secrets/passwords.txt` и `.env` добавлены в `.gitignore` и никогда не попадут в репозиторий. В git хранится только `.env.example` с placeholder-значениями.