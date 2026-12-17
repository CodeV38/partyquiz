# PROGRESS.md — Журнал сессий

## Где остановились (Current Status)
- Реализованы все этапы 1–5 из `PLAN.md`: backend (FastAPI + WebSocket + SQLite), frontend (React/Vite/Tailwind, экраны `/`, `/screen/:code`, `/host/:code`, `/play/:code`, `/admin`, `/results/:code`), Telegram-бот (aiogram 3.x), тесты, e2e-прогон и Docker-деплой.
- Backend-тесты: `53 passed` (`backend/tests/`). Frontend собирается без ошибок (`npm run build`). Сквозной WS-прогон (соло: `multiple_choice` / `speed_choice` / `buzzer` / музыка / личный раунд; команды: MC + BUZZ) пройден.
- Docker Compose (backend + frontend/Nginx + bot) собран и проверен через reverse proxy, включая WebSocket `/ws/`.
- **Следующий шаг:** заполнить `.env` реальным `BOT_TOKEN` от `@BotFather` и провести живой прогон Telegram-анкеты; при выкладке на VPS — TLS-сертификат перед Nginx (WSS) и регулярный `python scripts/backup.py` по cron.

## Сделано за последние сессии (Recent Done)
- **Этап 0:** документация (`AGENTS.md`, `.clinerules`, `SPEC.md`, `PLAN.md`, `PROGRESS.md`, `README.md`, `docs/*`), `.gitignore`, `.env.example`, проектные скиллы `.agents/skills/*`.
- **Этап 1:** каркас `backend/`, `frontend/`, `bot/`, `data/media/`; SQLAlchemy-модели (18 таблиц, включая `question_bank`, `rooms`, `teams`, `players`, `player_sessions`, `survey_questions`, `survey_responses`, `telegram_links`, `rounds`, `questions`, `answers`, `question_history`, `game_sessions`, `game_events`, `score_events`); сиды: 14 вопросов анкеты и 30 стартовых вопросов.
- **Этап 2:** REST API комнат/игроков/команд, сборка раундов (ручная/рандомная/личная), банк вопросов (CRUD, фильтры, сортировка, поиск), импорт JSON/CSV/`.siq` (защита от Zip Slip и лимиты), загрузка медиа, поиск музыки через iTunes Search API, AI-генератор паков; bot API с `X-Bot-Secret`; WebSocket-протокол (`/ws/:code?role=screen|host|player`), серверный таймер, BUZZ через `asyncio.Lock` и UTC, пауза/восстановление после перезапуска, приватность правильных ответов (в `BUZZER_LOCKED` подсказка только ведущему).
- **Этап 3:** frontend на Vite + React 18 + TypeScript + Tailwind v4 + framer-motion; UI-библиотека, `useGameSocket` с переподключением, все экраны и админка; визуальный QA через Playwright MCP (`1440x900` и `390x844`), исправлены favicon, подиум, подписи фильтров; `0 console.error`.
- **Этап 4:** Telegram-бот на aiogram 3.x: deep-link `/start room_<code>`, FSM-анкета с «Пропустить»/«Оставить как есть», `/edit`, `/cancel`, привязка Telegram к браузерному игроку; `BackendClient` проверен против временного backend.
- **Этап 5:**
  - Тесты `test_game_engine.py` (полный цикл MC, бонус `speed_choice`, BUZZ: один победитель при одновременных нажатиях, неверный→верный вердикт, приватность, команда, личный вопрос/наблюдатель, пауза/восстановление, таймаут, `times_played`/`question_history`), `test_api.py` (комнаты, вход, команды, bot API, привязка, банк, импорт, медиа, сборка раундов и личный раунд), `test_question_generator.py`, `test_siq_importer.py`, `test_pack_importers.py`.
  - Исправлены найденные баги: автоопределение разделителя CSV (`;`/`,`/таб) и cp1251; регистронезависимость для кириллицы в SQLite через пользовательскую функцию `casefold()` (дубли имён/команд, поиск по банку); сброс `room.buzzer_winner_id` после неверного вердикта BUZZ.
  - Сквозной e2e-прогон по реальным REST + WebSocket: соло-комната (3 механики, музыкальный раунд с аудио-медиа, личный раунд с наблюдателем) и командная комната (счёт команды, блокировка второго ответа и BUZZ сокомандника); проверена авторизация WS.
  - Деплой: `backend/Dockerfile`, `frontend/Dockerfile` + `frontend/nginx.conf` (прокси `/api`, `/media`, `/ws`), `bot/Dockerfile`, `docker-compose.yml`, `.dockerignore`, `scripts/backup.py` (SQLite backup API + медиа + ротация), обновлён `docs/DEPLOYMENT.md`.

## Известные проблемы и долги (Issues)
- Реальный Telegram-бот не запускался с `@BotFather` — нужен `BOT_TOKEN`; проверены импорт, роутер и HTTP-клиент на временном backend.
- Миграции Alembic не настроены: схема создаётся через `Base.metadata.create_all`; при изменении моделей существующую БД нужно пересоздавать или добавлять миграции.
- Поиск музыки через iTunes Search API требует интернет-доступа; в тестах подменяется моком.
- Опциональный AI-генератор требует `OPENAI_API_KEY`; без ключа возвращает понятную ошибку 400.
- Локальная `data/partyquiz.db` содержит тестовые комнаты (например, `KRH3L`), в git не попадает.

## Принятые решения (Decisions)
- **Стек:** FastAPI + WebSockets + SQLite (backend), React + Vite + Tailwind + Framer Motion (frontend), `aiogram` 3.x (бот) — минимальный порог входа и простой деплой на одном VPS.
- **Честный buzzer:** время нажатия фиксируется строго на сервере с блокировкой `asyncio.Lock`, время хранится в UTC/epoch ms.
- **Генерация дистракторов для личного раунда:** сначала берутся ответы других участников на тот же вопрос, при нехватке — fallback из словаря (и опционально LLM).
- **База вопросов:** `question_bank` отделена от `questions` комнаты, чтобы вести учёт сыгранных вопросов (`times_played`, `question_history`); сборка раундов ручная и рандомная, импорт `.siq`, JSON, CSV, поиск музыки iTunes и AI-генерация.
- **Безопасность:** `ADMIN_TOKEN` опционален только для локальной разработки (иначе 401); `/api/bot/*` требует `BOT_API_SECRET` (иначе 503/401); правильные ответы и сырые анкеты не уходят клиентам до `reveal`; `.siq` проверяется на Zip Slip, зашифрованные файлы и лимиты размера/числа файлов.
- **Деплой:** Docker Compose с Nginx-прокси и WSS-совместимым `/ws/`; volume `./data:/app/data`; сид-файлы в образе (`/app/seeds`), резервные копии через `scripts/backup.py`.
- **MCP и локальные скиллы:** Context7 для актуальных библиотечных API, Playwright MCP для визуального QA (в `opencode.jsonc` настроен запуск через `msedge`).
- **Пометка в `PLAN.md`:** пользовательская строка «по соглосованию» сохранена без изменений.
