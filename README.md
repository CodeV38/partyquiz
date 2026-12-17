# PartyQuiz

Веб-платформа для проведения живых квиз-игр с подключением участников по QR-коду со смартфона. Поддерживает командный и личный режимы, выбор ответа на скорость, кнопку buzzer («кто быстрее нажал — тот отвечает»), конструктор игр из собственной базы вопросов (включая импорт паков `.siq` и поиск музыки через iTunes Search API) и **секретный личный раунд** на основе анкет из Telegram-бота.

## Требования
- Python 3.11+
- Node.js 20+
- Токен Telegram-бота (от `@BotFather`) для сбора личных анкет.

## Переменные окружения (`.env`)
Скопируйте `.env.example` в `.env` (`.env`, `data/*.db` и `data/media/` уже в `.gitignore`):

```env
DATABASE_URL=sqlite+aiosqlite:///../data/partyquiz.db
FRONTEND_BASE_URL=http://localhost:5173
ADMIN_TOKEN=
BOT_API_SECRET=change_me_bot_api_secret
BOT_TOKEN=your_telegram_bot_token
BOT_USERNAME=your_bot_username
BACKEND_BASE_URL=http://127.0.0.1:8000
# Опционально, для AI-генератора вопросов:
OPENAI_API_KEY=
OPENAI_BASE_URL=https://api.openai.com/v1
OPENAI_MODEL=gpt-4o-mini
```

## Быстрый старт (локально)

1. **Backend:**
```bash
cd backend
python -m venv .venv
.venv\Scripts\activate  # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```
При первом запуске база создаётся автоматически, загружаются 14 вопросов для анкеты и 30 стартовых вопросов.

2. **Frontend:**
```bash
cd frontend
npm install
npm run dev -- --host
```

3. **Telegram-бот (опционально):**
```bash
cd bot
pip install -r requirements.txt
python main.py
```

После запуска откройте `/` → «Создать игру» → `/admin` (соберите раунды из seed-вопросов или импортируйте вопросы) → откройте ТВ-экран `/screen/:roomCode` и пульт ведущего `/host/:roomCode` → игроки сканируют QR и заходят на `/play/:roomCode`.

## Тесты и сборка
```bash
cd backend && pytest -q
cd frontend && npm run build
```

## Документация
- `SPEC.md` — продуктовая спецификация.
- `docs/GAME_ENGINE.md`, `docs/GAME_RULES.md`, `docs/WEBSOCKET_PROTOCOL.md` — движок, правила, протокол.
- `docs/SECURITY.md`, `docs/TESTING.md`, `docs/DEPLOYMENT.md` — безопасность, тесты, деплой.
- `PLAN.md` — план разработки, `PROGRESS.md` — журнал сессий.

## MCP и навыки AI-агента
- `AGENTS.md` — правила проекта.
- `.agents/skills/party-ui-design/SKILL.md` — дизайн-система.
- `.agents/skills/layout-qa-playwright/SKILL.md` — чек-лист визуального QA через Playwright.

## Деплой
```bash
docker compose up --build -d
# если 80-й порт занят: HTTP_PORT=8080 docker compose up --build -d
```
Для боевого запуска используйте Nginx/Caddy с TLS, чтобы WebSocket работал по `wss://`, и задайте `ADMIN_TOKEN`, `BOT_API_SECRET`, `BOT_TOKEN`. Резервная копия БД и медиа: `python scripts/backup.py` (подробности — в `docs/DEPLOYMENT.md`).
