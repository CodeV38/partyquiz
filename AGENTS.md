# AGENTS.md — PartyQuiz

## Стек и версии
- **Backend**: Python 3.11+, FastAPI, Uvicorn, WebSockets, SQLAlchemy 2.x, SQLite (`aiosqlite`), `httpx` (для iTunes Search API / LLM).
- **Frontend**: Node.js 20+, Vite, React 18, TypeScript, Tailwind CSS, `framer-motion`, `lucide-react`, `qrcode.react`, `canvas-confetti`.
- **Telegram Bot**: Python 3.11+, `aiogram` 3.x (отдельный процесс, работает с backend через REST API).
- **Опционально (генерация паков и дистракторов)**: OpenAI-совместимый LLM API (через `.env`, с fallback на перемешивание ответов других участников и встроенный словарь).

## MCP-серверы
- **Context7 MCP**: перед написанием кода на `aiogram` 3.x, `framer-motion`, `Tailwind CSS` или `FastAPI WebSockets` сверяйся с актуальной документацией, не используй устаревшие API.
- **Playwright MCP**: после создания или правки любой страницы фронтенда обязательно открывай приложение в браузере, проверяй отсутствие ошибок в консоли и делай визуальную проверку вёрстки (Desktop `1440x900` для `/screen`, `/host` и `/admin`, Mobile `390x844` для `/play`).
- **Filesystem MCP**: необязателен — в OpenCode есть встроенные инструменты файлов. Подключай только для дополнительных внешних каталогов.
- **SQLite MCP** (опционально): только для тестовой БД в режиме чтения; не давать агенту рабочую БД с анкетами.

## Локальные скиллы проекта (`.agents/skills/*/SKILL.md`)
Перед задачами по соответствующему профилю **обязательно прочитай нужный скилл**:
- `.agents/skills/party-ui-design/SKILL.md` — перед любой работой над UI, цветами, шрифтами, анимациями и мобильной вёрсткой.
- `.agents/skills/layout-qa-playwright/SKILL.md` — после вёрстки или правок фронтенда для визуального QA через Playwright MCP.

## Команды запуска и проверки
```bash
# Backend (из корня проекта)
cd backend && python -m venv .venv && .venv\Scripts\activate  # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# Frontend
cd frontend && npm install
npm run dev

# Telegram Bot
cd bot && pip install -r requirements.txt
python main.py

# Линтер / тесты / сборка
cd backend && pytest
cd frontend && npm run build
```

## Структура папок
- `.agents/skills/` — проектные скиллы для AI-агента (дизайн-система, QA вёрстки).
- `docs/` — `GAME_ENGINE.md`, `GAME_RULES.md`, `WEBSOCKET_PROTOCOL.md`, `SECURITY.md`, `TESTING.md`, `DEPLOYMENT.md`.
- `backend/app/` — FastAPI приложение: `main.py`, `models.py`, `schemas.py`, `ws_manager.py`, `game_engine.py`, `routers/`, `services/` (`question_generator.py`, `siq_importer.py`, `pack_importers.py`, `music_search.py`, `ai_pack_generator.py`).
- `frontend/src/` — React-клиент: `pages/HomePage.tsx`, `ScreenPage.tsx`, `HostPage.tsx`, `PlayerPage.tsx`, `ResultsPage.tsx`, `AdminPage.tsx`, `components/ui/`, `hooks/useGameSocket.ts`.
- `bot/` — Telegram-бот для сбора личных анкет: `main.py`, `handlers/`, `questions_bank.py`, `api_client.py`.
- `data/` — локальная SQLite БД (`partyquiz.db`), распакованные медиафайлы (`data/media/`) и сид-файлы (`survey_questions.json`, `general_questions.json`).

## Жёсткие ограничения
- Никогда не хардкодить токены, ключи API и секреты — все они только в `.env`.
- Обязательно держать `.env`, `data/*.db`, `data/media/` и `node_modules/` в `.gitignore`.
- Не удалять рабочие модули и существующие таблицы БД без согласования.
- Не раскрывать правильные ответы и чужие анкеты в WebSocket-сообщениях клиентам до фазы `reveal`.
- При обработке «кнопки на скорость» (`buzzer`) время нажатия фиксировать строго на сервере (UTC timestamp + `asyncio.Lock`), не доверяя часам клиента.
- При распаковке `.siq` (ZIP) проверять пути файлов на защиту от Zip Slip (path traversal) и ограничивать размер загружаемого архива.

## Правило языка
Отвечай пользователю и обновляй `PLAN.md` и `PROGRESS.md` на русском языке. Весь код, названия файлов, переменных, функций, маршрутов и таблиц БД пиши на английском (комментарии в коде - на русском).

## Правило памяти и плана
Перед началом работы читай `PLAN.md` и `PROGRESS.md`. После завершения задачи отмечай выполненные пункты `[x]` в `PLAN.md` (и при необходимости корректируй шаги плана, если меняются требования) и обновляй `PROGRESS.md` (краткий итог сессии, точка остановки и следующий шаг).
