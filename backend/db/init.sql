-- =========================================================
-- QuestStudio — схема БД (Задание 2)
-- 22 сущности по UML-диаграмме + связи
-- Выполняется автоматически при первом старте контейнера db
-- =========================================================

-- ---------------------------------------------------------
-- ПЕРЕЧИСЛИМЫЕ ТИПЫ (ENUM)
-- ---------------------------------------------------------
CREATE TYPE hostility       AS ENUM ('hostile', 'neutral', 'friendly');
CREATE TYPE campaign_status AS ENUM ('draft', 'in_progress', 'completed', 'archived');
CREATE TYPE quest_status    AS ENUM ('not_started', 'in_progress', 'completed', 'failed');

-- ---------------------------------------------------------
-- 1.7 User — пользователь системы
-- ---------------------------------------------------------
CREATE TABLE users (
    id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    username   VARCHAR(64)  NOT NULL UNIQUE,
    email      VARCHAR(255) NOT NULL UNIQUE,
    password   TEXT         NOT NULL,              -- хэш пароля
    created_at TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    online     TIMESTAMPTZ,                        -- последняя активность
    updated    TIMESTAMPTZ                         -- время обновления профиля
);

-- ---------------------------------------------------------
-- 1.13 Model (AI) — модель искусственного интеллекта
-- ---------------------------------------------------------
CREATE TABLE ai_models (
    id     UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    code   VARCHAR(64) NOT NULL UNIQUE,
    prompt TEXT,                                   -- системный промпт модели
    type   VARCHAR(32) NOT NULL DEFAULT 'llm'      -- llm | embedding | ...
);

-- ---------------------------------------------------------
-- 1.4 Class — класс персонажа
-- ---------------------------------------------------------
CREATE TABLE classes (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name        VARCHAR(64) NOT NULL UNIQUE,
    description TEXT
);

-- ---------------------------------------------------------
-- 1.5 Race — раса персонажа
-- ---------------------------------------------------------
CREATE TABLE races (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name        VARCHAR(64) NOT NULL UNIQUE,
    description TEXT
);

-- ---------------------------------------------------------
-- 1.1 character — базовая сущность персонажа (родительская)
-- Наследуется таблицами player_characters и npcs (INHERITS)
-- ---------------------------------------------------------
CREATE TABLE characters (
    id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name       VARCHAR(128) NOT NULL,
    level      INTEGER NOT NULL DEFAULT 1,
    experience INTEGER NOT NULL DEFAULT 0,
    hp         INTEGER NOT NULL DEFAULT 10,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ---------------------------------------------------------
-- 1.22 Specifications — характеристики персонажа (1:1)
-- Связь 34: character 1:1 Specifications «Имеет»
-- ---------------------------------------------------------
CREATE TABLE specifications (
    id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    character_id UUID NOT NULL UNIQUE REFERENCES characters(id) ON DELETE CASCADE,
    strength     INTEGER NOT NULL DEFAULT 10,
    dexterity    INTEGER NOT NULL DEFAULT 10,
    constitution INTEGER NOT NULL DEFAULT 10,
    intelligence INTEGER NOT NULL DEFAULT 10,
    wisdom       INTEGER NOT NULL DEFAULT 10,
    charisma     INTEGER NOT NULL DEFAULT 10
);

-- ---------------------------------------------------------
-- 1.6 Ability — способность (Связь 7: Ability N:1 Class)
-- ---------------------------------------------------------
CREATE TABLE abilities (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name        VARCHAR(128) NOT NULL,
    description TEXT,
    class_id    UUID REFERENCES classes(id) ON DELETE SET NULL
);

-- ---------------------------------------------------------
-- 1.15 Continent — континент
-- ---------------------------------------------------------
CREATE TABLE continents (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name        VARCHAR(128) NOT NULL,
    description TEXT,
    history     TEXT
);
-- ---------------------------------------------------------
-- 1.9 World — игровой мир (Связь 25: Continent 1:N World)
-- ---------------------------------------------------------
CREATE TABLE worlds (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name        VARCHAR(128) NOT NULL,
    description TEXT,
    history     TEXT,
    continent_id UUID REFERENCES continents(id) ON DELETE SET NULL
);

-- ---------------------------------------------------------
-- 1.8 Campaign — игровая кампания
-- Связи 8 (User 1:N), 10 (World 1:N)
-- ---------------------------------------------------------
CREATE TABLE campaigns (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name        VARCHAR(128) NOT NULL,
    description TEXT,
    status      campaign_status NOT NULL DEFAULT 'draft',
    user_id     UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,   -- создатель
    world_id    UUID REFERENCES worlds(id) ON DELETE SET NULL,          -- мир кампании
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    deleted_at  TIMESTAMPTZ                                             -- мягкое удаление
);

-- ---------------------------------------------------------
-- 1.10 Location — локация игрового мира (Связи 11, 30)
-- ---------------------------------------------------------
CREATE TABLE locations (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name        VARCHAR(128) NOT NULL,
    description TEXT,
    world_id    UUID NOT NULL REFERENCES worlds(id) ON DELETE CASCADE
);

-- ---------------------------------------------------------
-- 1.12 item — игровой предмет
-- ---------------------------------------------------------
CREATE TABLE items (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name        VARCHAR(128) NOT NULL,
    description TEXT,
    weight      NUMERIC(10, 3) NOT NULL DEFAULT 0 CHECK (weight >= 0)
);

-- ---------------------------------------------------------
-- 1.11 holder — хранилище предметов (связь 12: item 1:N holder)
-- ---------------------------------------------------------
CREATE TABLE holders (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    item_id     UUID NOT NULL REFERENCES items(id) ON DELETE CASCADE,
    type        VARCHAR(32) NOT NULL,               -- inventory | chest | shop ...
    location_id UUID REFERENCES locations(id) ON DELETE SET NULL
);
-- ---------------------------------------------------------
-- 1.3 NPC — неигровой персонаж
-- Наследование от characters: общая PK-ссылка (composition),
-- что сохраняет целостность внешних ключей (в отличие от физического INHERITS)
-- ENUM Hostility; связь 30: Location 1:N NPC «Содержит»
-- ---------------------------------------------------------
CREATE TABLE npcs (
    id          UUID PRIMARY KEY REFERENCES characters(id) ON DELETE CASCADE,
    tag         VARCHAR(64) NOT NULL UNIQUE,
    description TEXT,
    needs       TEXT,
    hostility   hostility NOT NULL DEFAULT 'neutral',
    location_id UUID REFERENCES locations(id) ON DELETE SET NULL
);

-- ---------------------------------------------------------
-- 1.2 PlayerCharacter — игровой персонаж пользователя
-- (наследник characters через общую PK-ссылку)
-- Связи 1 (User 1:N), 4/5/6 (class/race/ability), 9 (Campaign N:1)
-- ---------------------------------------------------------
CREATE TABLE player_characters (
    id          UUID PRIMARY KEY REFERENCES characters(id) ON DELETE CASCADE,
    user_id     UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    class_id    UUID REFERENCES classes(id) ON DELETE SET NULL,
    race_id     UUID REFERENCES races(id) ON DELETE SET NULL,
    ability_id  UUID REFERENCES abilities(id) ON DELETE SET NULL,
    campaign_id UUID REFERENCES campaigns(id) ON DELETE SET NULL
);

-- M:N способностей у персонажа (дополнение к связи 6)
CREATE TABLE character_abilities (
    character_id UUID NOT NULL REFERENCES characters(id) ON DELETE CASCADE,
    ability_id   UUID NOT NULL REFERENCES abilities(id) ON DELETE CASCADE,
    PRIMARY KEY (character_id, ability_id)
);

-- ---------------------------------------------------------
-- 1.16 Country — страна (Связь 26: Continent 1:N Country)
-- ---------------------------------------------------------
CREATE TABLE countries (
    id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name         VARCHAR(128) NOT NULL,
    description  TEXT,
    history      TEXT,
    coordinates  TEXT,
    continent_id UUID REFERENCES continents(id) ON DELETE SET NULL
);

-- ---------------------------------------------------------
-- 1.17 City — город (Связь 27: Country 1:N City)
-- ---------------------------------------------------------
CREATE TABLE cities (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name        VARCHAR(128) NOT NULL,
    description TEXT,
    history     TEXT,
    people      INTEGER NOT NULL DEFAULT 0 CHECK (people >= 0),
    country_id  UUID REFERENCES countries(id) ON DELETE SET NULL
);

-- ---------------------------------------------------------
-- 1.18 Religion — религия (Связь 28: N:M с City)
-- ---------------------------------------------------------
CREATE TABLE religions (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name        VARCHAR(128) NOT NULL,
    description TEXT,
    history     TEXT
);

-- Промежуточная таблица для N:M «Религия распространяется в город»
CREATE TABLE city_religions (
    city_id     UUID NOT NULL REFERENCES cities(id) ON DELETE CASCADE,
    religion_id UUID NOT NULL REFERENCES religions(id) ON DELETE CASCADE,
    PRIMARY KEY (city_id, religion_id)
);

-- ---------------------------------------------------------
-- 1.19 Monument — памятник или исторический объект (Связь 29)
-- ---------------------------------------------------------
CREATE TABLE monuments (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name        VARCHAR(128) NOT NULL,
    description TEXT,
    history     TEXT,
    city_id     UUID REFERENCES cities(id) ON DELETE SET NULL
);

-- ---------------------------------------------------------
-- 1.14 Quest — игровое задание (связи 20, 24)
-- ---------------------------------------------------------
CREATE TABLE quests (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    title       VARCHAR(255) NOT NULL,
    description TEXT,
    status      quest_status NOT NULL DEFAULT 'not_started',
    world_id    UUID REFERENCES worlds(id) ON DELETE SET NULL,      -- где происходит
    model_id    UUID REFERENCES ai_models(id) ON DELETE SET NULL    -- кем сгенерирован
);

-- ---------------------------------------------------------
-- Связи ИИ-модели: генерирует сущности мира (связи 14–22)
-- ---------------------------------------------------------
ALTER TABLE locations  ADD COLUMN generated_by UUID REFERENCES ai_models(id) ON DELETE SET NULL;
ALTER TABLE worlds     ADD COLUMN generated_by UUID REFERENCES ai_models(id) ON DELETE SET NULL;
ALTER TABLE religions  ADD COLUMN generated_by UUID REFERENCES ai_models(id) ON DELETE SET NULL;
ALTER TABLE cities     ADD COLUMN generated_by UUID REFERENCES ai_models(id) ON DELETE SET NULL;
ALTER TABLE countries  ADD COLUMN generated_by UUID REFERENCES ai_models(id) ON DELETE SET NULL;
ALTER TABLE continents ADD COLUMN generated_by UUID REFERENCES ai_models(id) ON DELETE SET NULL;
ALTER TABLE npcs       ADD COLUMN generated_by UUID REFERENCES ai_models(id) ON DELETE SET NULL;
ALTER TABLE monuments  ADD COLUMN generated_by UUID REFERENCES ai_models(id) ON DELETE SET NULL;

-- ---------------------------------------------------------
-- 1.21 CHAT — чат (связь 32: CHAT N:1 Campaign)
-- ---------------------------------------------------------
CREATE TABLE chats (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    campaign_id UUID REFERENCES campaigns(id) ON DELETE CASCADE,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ---------------------------------------------------------
-- 1.20 Message — сообщение (связи 23, 31, 33)
-- ---------------------------------------------------------
CREATE TABLE messages (
    id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at   TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    text         TEXT,                              -- текст сообщения
    sender       VARCHAR(128),                      -- отображаемое имя отправителя
    chat_id      UUID NOT NULL REFERENCES chats(id) ON DELETE CASCADE,
    character_id UUID REFERENCES characters(id) ON DELETE SET NULL,
    model_id     UUID REFERENCES ai_models(id) ON DELETE SET NULL     -- ИИ-сообщение
);

-- ---------------------------------------------------------
-- ИНДЕКСЫ для внешних ключей и поиска
-- ---------------------------------------------------------
CREATE INDEX idx_campaigns_user     ON campaigns(user_id);
CREATE INDEX idx_player_char_user   ON player_characters(user_id);
CREATE INDEX idx_npcs_location      ON npcs(location_id);
CREATE INDEX idx_locations_world    ON locations(world_id);
CREATE INDEX idx_quests_world       ON quests(world_id);
CREATE INDEX idx_countries_cont     ON countries(continent_id);
CREATE INDEX idx_cities_country     ON cities(country_id);
CREATE INDEX idx_monuments_city     ON monuments(city_id);
CREATE INDEX idx_holders_item       ON holders(item_id);
CREATE INDEX idx_messages_chat      ON messages(chat_id);
CREATE INDEX idx_messages_char      ON messages(character_id);
CREATE INDEX idx_chats_campaign     ON chats(campaign_id);

-- =========================================================
-- СТАРТОВЫЕ ДАННЫЕ (справочники D&D 5e + демо AI-модели)
-- =========================================================
INSERT INTO classes (name, description) VALUES
    ('Воин',       'Мастер ближнего боя в тяжёлой броне.'),
    ('Волшебник',  'Повелитель арканной магии, изучающий заклинания.'),
    ('Плут',       'Ловкий боевик, специализирующийся на скрытности.'),
    ('Жрец',       'Слуга богов, владеющий божественной магией.');

INSERT INTO races (name, description) VALUES
    ('Человек',    'Универсальная и амбициозная раса.'),
    ('Эльф',       'Изявный народ, живущий в гармонии с природой.'),
    ('Дварф',      'Коренастый мастер ремёсел и горный дел.'),
    ('Тифлинг',    'Наследник инфернальной крови.');

INSERT INTO abilities (name, description, class_id) VALUES
    ('Action Surge', 'Additional action on your turn.',   (SELECT id FROM classes WHERE name = 'Воин')),
    ('DivineSmite',   'Radiant damage on a melee hit.',   (SELECT id FROM classes WHERE name = 'Воин')),
    ('Fireball',      'Exploding 20-ft radius fireball.', (SELECT id FROM classes WHERE name = 'Волшебник')),
    ('SneakAttack',   'Extra damage when attacking from stealth.', (SELECT id FROM classes WHERE name = 'Плут'));

INSERT INTO ai_models (code, prompt, type) VALUES
    ('gpt-4o-mini', 'Ты — ассистент мастера D&D. Генерируй квесты, NPC и описания локаций в жанре фэнтези.', 'llm'),
    ('quest-gen-v1', 'Генератор сюжетных линий для настольной ролевой игры.', 'llm')
ON CONFLICT (code) DO NOTHING;

-- Три ИИ-роли бизнес-логики (Задание 3): у каждой своя модель и настройки
INSERT INTO ai_models (code, prompt, type) VALUES
    ('orchestrator',
     'Оркестратор QuestStudio: проверяет сообщение на безопасность и промпт-инъекции, '
     'маршрутизирует его НПС или Архитектору, формирует контекст для следующего ИИ. '
     'Модель: gpt-4o-mini, температура 0.0 (точная классификация).', 'llm'),
    ('architect',
     'Архитектор QuestStudio: создаёт кампанию и игровой мир, наполняет его локациями, '
     'генерирует первые квесты. Модель: gpt-4o, температура 0.8 (креативная генерация).', 'llm'),
    ('npc',
     'НПС QuestStudio: отыгрывает роль неигрового персонажа в характере, '
     'используя его описание, потребности и уровень враждебности. '
     'Модель: gpt-4o-mini, температура 0.9 (экспрессивный отыгрыш).', 'llm')
ON CONFLICT (code) DO NOTHING;

-- Демо-НПС для тестов отыгрыша (базовая запись в characters + профиль в npcs)
WITH c AS (
    INSERT INTO characters (name) VALUES ('Гаррен Старый') RETURNING id
)
INSERT INTO npcs (id, tag, description, needs, hostility)
SELECT c.id, 'ranger_old',
       'Мудрый следопыт, знающий все тропы Леса Шёплота. Помнит карту старых дорогий.',
       'ищет молодого ученика, чтобы передать опыт', 'friendly'
FROM c;

-- =========================================================
-- ЗАДАНИЕ 5: Заклинания, свиток Known Spells, инвентарь персонажа
-- =========================================================

CREATE TABLE IF NOT EXISTS spells (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name            VARCHAR(128) NOT NULL UNIQUE,
    level           INTEGER NOT NULL DEFAULT 0,       -- 0 = заговор / орисан
    school          VARCHAR(64),                      -- школа магии
    description     TEXT,
    allowed_classes TEXT[]                            -- какие классы знают; NULL = все
);

-- Известные заклинания персонажа (свиток заклинаний)
CREATE TABLE IF NOT EXISTS character_spells (
    character_id UUID NOT NULL REFERENCES player_characters(id) ON DELETE CASCADE,
    spell_id     UUID NOT NULL REFERENCES spells(id) ON DELETE CASCADE,
    PRIMARY KEY (character_id, spell_id)
);

-- Инвентарь: предметы, которые несёт персонаж
ALTER TABLE holders ADD COLUMN IF NOT EXISTS character_id UUID
    REFERENCES player_characters(id) ON DELETE CASCADE;
CREATE INDEX IF NOT EXISTS idx_holders_character ON holders(character_id);

-- Заклинания классики D&D (названия) с авторскими описаниями
INSERT INTO spells (name, level, school, description, allowed_classes) VALUES
    ('Огненный снаряд',    0, 'Вызов',       'Снующаяся вспышка пламени летит в цель и опаливает её.', ARRAY['Волшебник']),
    ('Свет',               0, 'Воплощение',  'Левитирующий шар света над ладонью освещает окрестности.', ARRAY['Жрец','Волшебник']),
    ('Волшебная стрела',   1, 'Воплощение',  'Три неуловимые магические дротики настигают врага.', ARRAY['Волшебник']),
    ('Броня мага',         1, 'Ограждение',  'Тонкая пелена магической силы обёртывает тело и укрепляет его.', ARRAY['Волшебник']),
    ('Щит',                1, 'Ограждение',  'Невидимая преграда встаёт между вами и угрозой в ответ на удар.', ARRAY['Волшебник']),
    ('Лечение ран',        1, 'Воплощение',  'Прикосновение тёплого света затягивает открытые раны союзника.', ARRAY['Жрец']),
    ('Лечащее слово',      1, 'Воплощение',  'Короткая молитва возвращает павшего товарища на ноги.', ARRAY['Жрец']),
    ('Обнаружение магии', 1, 'Прорицание',  'На миг вы чувствуете ауру активной магии вокруг себя.', ARRAY['Жрец','Волшебник']),
    ('Туманный шаг',       2, 'Коннурация',  'В туманной вспышке вы телепортируетесь к свободному пространству.', ARRAY['Волшебник']),
    ('Удержание личности', 2, 'Очарование',  'Небесные узы сковывают ноги цели и роняют её навзничь.', ARRAY['Жрец']),
    ('Духовное оружие',    2, 'Воплощение',  'Призрачный образ оружия божества материализуется и бьёт врагов.', ARRAY['Жрец']),
    ('Огненный шар',       3, 'Вызов',       'Полоса пламени вспыхивает ослепительным взрывом на большой площади.', ARRAY['Волшебник']),
    ('Контрзаклинание',    3, 'Ограждение',  'Вы прерываете заклинание врага в самый момент его плетения.', ARRAY['Волшебник']),
    ('Оживление',          3, 'Некромантия', 'Слова силы возвращают к жизни недавно павшего союзника.', ARRAY['Жрец']),
    ('Рассеивание магии',  3, 'Ограждение',  'Вы растворяете постоянную магию с предмета или существа.', ARRAY['Жрец','Волшебник'])
ON CONFLICT (name) DO NOTHING;

-- Стартовый набор снаряжения для новых персонажей
INSERT INTO items (name, description, weight)
SELECT v.name, v.description, v.weight::numeric
FROM (VALUES
    ('Длинный меч',       'Клинок, выкованный для решительных ударов.', 3.0),
    ('Короткий меч',      'Лёгкий клинок для стремительных атак.', 2.0),
    ('Кинжал',            'Легко скрывается в рукаве.', 0.5),
    ('Посох',             'Простое древко странствующего мага.', 2.0),
    ('Молот',             'Тяжёлый молот культа света.', 5.0),
    ('Фонарь',            'Освещает тёмные коридоры.', 1.0),
    ('Священный символ',  'Фокус божественной магии.', 0.5),
    ('Аптечка',           'Перевязки и целебные снадобья.', 1.0),
    ('Зелье лечения',     'Мутная жидкость, возвращающая силы.', 0.5),
    ('Рационы (3 дня)',   'Сушёная еда в котомке искателя приключений.', 3.0),
    ('Книга заклинаний',  'Личный сборник формул чародея.', 3.0),
    ('Инструменты вора',  'Отмычки для замков и карманов.', 1.0)
) AS v(name, description, weight)
WHERE NOT EXISTS (SELECT 1 FROM items i WHERE i.name = v.name);