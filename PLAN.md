# PLAN.md — План разработки PartyQuiz

> Примечание: агент отмечает выполненные пункты `[x]` и может обновлять или добавлять шаги плана по соглосованию.

## Этап 1: Каркас проекта и база данных
- [x] **1.1.** Инициализировать структуру папок (`backend/`, `frontend/`, `bot/`, `data/media/`), `.gitignore` и `.env.example`.
- [x] **1.2.** Настроить FastAPI + SQLAlchemy + SQLite (`backend/app/models.py`, `backend/app/database.py`), включая таблицы `question_bank`, `rooms`, `teams`, `players`, `survey_questions`, `survey_responses`, `rounds`, `questions`, `answers`.
- [x] **1.3.** Подготовить сид-данные: `survey_questions` (12–15 личных вопросов) и `data/general_questions.json` (стартовые паки по фильмам, мультфильмам, сериалам, музыке и общим знаниям).

## Этап 2: Backend API, библиотека вопросов и игровой движок
- [x] **2.1.** Реализовать REST API комнат, игроков и команд (`POST /api/rooms`, `GET /api/rooms/{code}`, `POST /api/rooms/{code}/players`).
- [x] **2.2.** Реализовать внутренний API для Telegram-бота (`GET /api/bot/survey-questions`, `POST /api/bot/submissions`) с проверкой `BOT_API_SECRET`.
- [x] **2.3.** Написать генератор личных вопросов `services/question_generator.py` (подбор дистракторов из ответов других участников + fallback-словарь / опционально LLM).
- [x] **2.4.** Реализовать `ws_manager.py` и `game_engine.py`: стейт-машина игры, серверный таймер, подсчёт очков за `multiple_choice` / `speed_choice`, атомарная блокировка `buzzer` через `asyncio.Lock` и инкремент `times_played`.
- [x] **2.5.** Реализовать CRUD и фильтрацию базы вопросов (`question_bank`), трекинг сыгранных вопросов и эндпоинт сборки раундов (`POST /api/rooms/{code}/rounds/build` — ручной и рандомный режимы).
- [x] **2.6.** Реализовать загрузчики из сети: импорт `.siq` архивов (`services/siq_importer.py` с защитой от Zip Slip и раздачей медиа), импорт JSON, поиск музыкальных превью через iTunes Search API (`services/music_search.py`) и AI-генератор паков по теме (`services/ai_pack_generator.py`).

## Этап 3: Frontend (дизайн-система, экраны и Playwright QA)
- [x] **3.1.** Настроить Vite + React + TypeScript + Tailwind CSS + `framer-motion` + `lucide-react` + `qrcode.react` + `canvas-confetti` (сверить актуальные конфиги через Context7 MCP) и хук `useGameSocket.ts` с автопереподключением.
- [x] **3.2.** Собрать базовую UI-библиотеку в `frontend/src/components/ui/` по скиллу `.agents/skills/party-ui-design.md` (стеклянные карточки, анимированный таймер, кнопки A/B/C/D с иконками, неоновая кнопка `BUZZ`, бейдж личного раунда).
- [x] **3.3.** Сделать главную страницу `/` (создание комнаты и вход по коду).
- [x] **3.4.** Сделать экран ведущего `/host/:roomCode` (QR-код входа в игру и QR-код Telegram-бота на белых подложках, лобби, сцена вопроса в `100vh`, встроенный аудио-плеер для музыки, таймер, buzzer-плашка, анимированный лидерборд и финальный подиум с конфетти).
- [x] **3.5.** Сделать мобильный клиент игрока `/play/:roomCode` (`100dvh`, крупные кнопки ответа, огромная кнопка `BUZZ`, виброотдача, сохранение сессии в `localStorage`).
- [x] **3.6.** Сделать панель `/admin`:
  - Вкладка **База вопросов**: просмотр по разделам, фильтры (сложность, медиа, «несыгранные»), предпрослушка аудио, загрузка `.siq` / JSON, поиск музыки через iTunes и AI-генерация.
  - Вкладка **Конструктор игры**: сборка раундов (рандом по фильтрам или ручной выбор вопросов из разделов), статус анкет, QR-код на бота и генерация личного раунда.
- [x] **3.7.** Провести визуальный и функциональный QA всех экранов через **Playwright MCP** по скиллу `.agents/skills/layout-qa-playwright.md` (`1440x900` и `390x844`) и поправить все найденные огрехи вёрстки.

## Этап 4: Telegram-бот для сбора личных анкет
- [x] **4.1.** Настроить `aiogram` 3.x и обработку deep-link `/start room_<code>` (сверить актуальный API через Context7 MCP).
- [x] **4.2.** Реализовать FSM-опросник с кнопками «Пропустить» и возможностью редактировать ответы (`/edit`).
- [x] **4.3.** Связать бота с backend API (`api_client.py`) и протестировать отправку анкет от нескольких тестовых пользователей.

## Этап 5: Полировка и запуск
- [x] **5.1.** Провести сквозной прогон игры (хост + 2–4 игрока / команды) для всех 3 механик ответа, музыкального раунда и личного раунда.
- [x] **5.2.** Добавить базовые тесты для `game_engine.py`, `question_generator.py` и `siq_importer.py`.
- [x] **5.3.** Подготовить `docker-compose.yml` и проверить запуск в продакшен-окружении за reverse proxy (WSS для WebSocket).

## Этап 6: LLM-клиент, локализация деплоя и публикация на GitHub
- [x] **6.1.** Реализовать общий LLM-клиент `services/llm_client.py` на `LLM_BASE_URL` / `LLM_API_KEY` / `LLM_MODEL` / `LLM_THINKING` (default `false`) с опциональным резервом `LLM_FALLBACK_*`, отключением рассуждений DeepSeek (`thinking`) и OpenRouter (`reasoning.enabled`), JSON-режимом и цепочкой primary → fallback. Перевести `ai_pack_generator.py` и личный раунд на `complete_json`.
- [x] **6.2.** Сделать генерацию дистракторов личного раунда одним строго обезличенным батч-запросом (только `id`, категория и правильный ответ, без имён); при недоступности LLM — fallback на ответы других игроков и локальный словарь. Покрыть тестами (`tests/test_llm_client.py`).
- [x] **6.3.** Docker/бот/фронтенд: `env_file: .env` для `backend` и `bot` в `docker-compose.yml`; корректное отключение бота при пустом/заглушечном `BOT_TOKEN` (лог `Telegram bot disabled: BOT_TOKEN not set`, код 0); относительные `/api` и `ws(s)://<host>/ws`, QR-коды от `window.location.origin`, включая QR входа в игру в лобби `/host`.
- [x] **6.4.** Подготовить репозиторий к публикации: актуальный `.gitignore` (`.env`, `data/*.db`, `data/media/`, `node_modules/`, `.venv/`, `__pycache__/`, `dist/`), `.env.example` со всеми переменными и безопасными заглушками (включая `MEDIA_DIR`, `SEED_DIR`, `HTTP_PORT`), полноценный `README.md` на русском (шапка с `docs/preview.png`, возможности, стек, `.env`, варианты ИИ A/B/C в `<details>` с пометкой про Privacy OpenRouter, варианты запуска Docker/Wi‑Fi/dev/VPS), `LICENSE` (MIT), скриншоты `docs/preview.png`, `docs/screenshots/host-lobby.png` и `player-join.png`, актуализация `docs/DEPLOYMENT.md`, `docs/GAME_RULES.md`, `docs/SECURITY.md`.
- [x] **6.5.** Проверки: `pytest -q` (66 passed), `npm run build`, `docker compose config`, визуальный QA через Playwright MCP (`1440x900` и `390x844`, 0 `console.error`, без горизонтального скролла), проверка `git status` (`.env`, БД и медиа не отслеживаются).

## Этап 7: v1.1.0 — веб-анкета, start.bat, номинации и «Ва-банк»
- [x] **7.1.** Веб-анкета без Telegram: `GET/POST /api/rooms/{code}/survey` (имя, `client_id`, ответы; защита от дублей и перезапись до старта игры), хранение в `survey_responses` с синтетическим отрицательным `telegram_user_id` по `client_id`, общий личный раунд для веба и Telegram; mobile-first страница `/survey/:roomCode`; блок «Веб-анкета (без Telegram)» с копируемой ссылкой и QR на `/survey/:roomCode` в `/admin/builder`; fallback QR веб-анкеты в лобби `/screen` при отсутствии бота.
- [x] **7.2.** `start.bat` для Windows по Wi‑Fi (UTF-8 без BOM, CRLF, `chcp 65001`, первые строки ASCII до `chcp`): мастер `.env` при отсутствии файла (`BOT_TOKEN`, `BOT_USERNAME`, `LLM_API_KEY` с пропуском по Enter, случайный `BOT_API_SECRET`), определение Wi‑Fi IPv4 без loopback и виртуальных адаптеров, чтение `HTTP_PORT` из `.env`/`docker-compose.yml`, запись `FRONTEND_BASE_URL=http://<IP>:<PORT>`, `docker compose up -d`, ожидание сервера и открытие `/admin`; хелпер `scripts/windows_start_helpers.ps1`; флаг `--no-pause`.
- [x] **7.3.** Финальные номинации `compute_awards` в `game_engine.py`: «Самый быстрый палец», «Снайпер», «Лучший друг» и «Марафонец» — только при наличии данных; карточки `AwardsList` на финале `/host` под компактным пьедесталом (`Podium compact`).
- [x] **7.4.** «Ва-банк»: флаг `is_wager` в `question_bank`/`questions` (запрещён для `buzzer`) и в `/admin/bank`; в фазе `QUESTION_PREVIEW` игроки видят только тему и ставят 0..баланс через WS `submit_wager` (при 0 очков доступна ставка 0), бэкенд проверяет диапазон; вопрос, варианты и медиа скрыты от игроков и экрана до показа; верный ответ прибавляет ставку, неверный — вычитает; UI ставок в `PlayerPage`, прогресс ставок в `ScreenPage`/`HostPage`.
- [x] **7.5.** Тесты и QA: `backend/tests/test_v1_1_features.py` (6 тестов), полный прогон `pytest -q` — 72 passed; `npm run build`; Playwright QA `/survey/:roomCode` (390×844), финал `/host` (1440×900), «Ва-банк» на `/play` (390×844) и `/screen` (1440×900), админка (1440×900) — 0 ошибок консоли, без горизонтального скролла; `start.bat --no-pause` проверен на временной копии с заглушкой `docker`.
- [x] **7.6.** Документация и релиз v1.1.0: README (веб-анкета, номинации, «Ва-банк», `start.bat`, маршруты/`.env`), `.env.example`, `PROGRESS.md`, `PLAN.md`; коммит, тег `v1.1.0` и публикация GitHub Release.

## Этап 8 — v1.2.0
- [x] **8.1.** Добавить репетицию с тремя ботами и четырьмя пробными вопросами без влияния на историю банка.
- [x] **8.2.** Озвучить запуск вопроса, последние пять секунд, BUZZ, раскрытие ответа, результат игрока и финал. Разделить управление звуком ТВ и игрока.
- [x] **8.3.** Подключать телефон ведущего по одноразовому QR-коду в лобби и на паузе. Проверить восстановление управления после обновления страницы.
- [x] **8.4.** Загружать страницы по маршрутам. Уменьшить основной JS-файл с 502 до 301 КБ.
- [x] **8.5.** Настроить GitHub Actions для push и pull request, добавить серверные и сквозные тесты через Playwright MCP со встроенным Chromium. Выполнить локальную проверку сборки и игры до финала.
- [x] **8.6.** Подготовить релиз v1.2.0: проверить 83 серверных теста, сборку фронтенда и конфигурацию Docker Compose; выпустить коммит и тег `v1.2.0`.
