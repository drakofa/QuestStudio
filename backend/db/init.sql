-- QuestStudio: начальная схема БД (выполняется при первом старте контейнера)

CREATE TABLE IF NOT EXISTS campaigns (
    id          SERIAL PRIMARY KEY,
    name        VARCHAR(255) NOT NULL,
    description TEXT,
    created_at  TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS quests (
    id          SERIAL PRIMARY KEY,
    campaign_id INTEGER REFERENCES campaigns(id) ON DELETE CASCADE,
    title       VARCHAR(255) NOT NULL,
    prompt      TEXT,               -- запрос к ИИ для генерации
    ai_result   TEXT,               -- сгенерированный ИИ контент
    created_at  TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);