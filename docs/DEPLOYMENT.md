# DEPLOYMENT.md — развёртывание PartyQuiz

## Локальный запуск

1. Скопируйте `.env.example` в `.env`, при необходимости заполните `BOT_API_SECRET`, `BOT_TOKEN`, `BOT_USERNAME`, `ADMIN_TOKEN`, а для ИИ — `LLM_API_KEY` (и опционально `LLM_FALLBACK_*`). Без `LLM_API_KEY` игра работает без ИИ: AI-генератор паков вернёт ошибку 400, а личный раунд соберёт дистракторы локально.
2. Backend:
   ```bash
   cd backend
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
   ```
3. Frontend:
   ```bash
   cd frontend
   npm install
   npm run dev -- --host
   ```
4. Бот (опционально):
   ```bash
   cd bot
   pip install -r requirements.txt
   python main.py
   ```
5. Для игры с телефонов по Wi-Fi запустите frontend с `--host` и укажите в `.env` `FRONTEND_BASE_URL=http://<IP-ноутбука>:5173` (QR-коды формируются из `window.location.origin`, поэтому открывайте экран по IP, а не localhost).

## Docker Compose

1. Создайте `.env` из `.env.example` — он обязателен для `docker compose` (сервисы `backend` и `bot` читают его через `env_file`). Для локального Docker укажите `FRONTEND_BASE_URL=http://localhost` (или `http://<IP-ноутбука>` для игры по Wi-Fi), для продакшена — `ADMIN_TOKEN`, `BOT_API_SECRET`, `FRONTEND_BASE_URL=https://quiz.example.com`, при необходимости `BOT_TOKEN`/`BOT_USERNAME` и `LLM_API_KEY`.
2. Соберите и запустите:
   ```bash
   docker compose up --build -d
   # если 80-й порт занят: HTTP_PORT=8080 docker compose up --build -d
   ```
   После изменения `.env` пересоздайте контейнеры, чтобы они подхватили новые значения:
   ```bash
   docker compose up -d --force-recreate
   ```
3. Проверьте: `curl http://localhost/api/config` и `docker compose ps` (backend должен быть `healthy`).

Сервисы:
- `backend` (`backend/Dockerfile`) — FastAPI/Uvicorn на 8000, volume `./data:/app/data` (SQLite `partyquiz.db` и `media/`), healthcheck `/health`. Сид-файлы вопросов копируются в образ отдельно (`/app/seeds`), поэтому не затираются volume-монтированием.
- `frontend` (`frontend/Dockerfile`, `frontend/nginx.conf`) — multi-stage сборка Vite и раздача статики через Nginx на 80 (наружу публикуется `${HTTP_PORT:-80}`). Nginx проксирует:
  - `/api/` → `http://backend:8000` (REST);
  - `/media/` → `http://backend:8000` (картинки/аудио);
  - `/ws/` → `http://backend:8000` с `Upgrade`/`Connection: upgrade` и таймаутом 3600 с (WebSocket);
  - остальные пути → `index.html` (SPA-маршруты `/screen/:code`, `/host/:code`, `/play/:code`, `/admin`, `/results/:code`).
- `bot` (`bot/Dockerfile`) — Telegram-бот; при пустом `BOT_TOKEN` завершается с кодом 0 и не перезапускается (`restart: on-failure`), `BACKEND_BASE_URL` внутри сети Compose указывает на `http://backend:8000`.

### HTTPS и WSS за reverse proxy

Контейнер `frontend` отдаёт HTTP на 80. Для продакшена поставьте перед ним Caddy/Traefik/внешний Nginx с TLS-сертификатом (Let's Encrypt) и проксированием на `127.0.0.1:${HTTP_PORT:-80}` с заголовками `Host`, `X-Forwarded-Proto` и поддержкой WebSocket Upgrade. Клиент сам выбирает `wss://`, если страница открыта по HTTPS, — backend и фронтенд менять не нужно. Убедитесь, что `FRONTEND_BASE_URL` начинается с `https://`, а `client_max_body_size` внешнего прокси не меньше 60 МБ (импорт `.siq`).

## Резервное копирование

- SQLite-файл `data/partyquiz.db` и `data/media/` копируются вместе перед обновлением/миграцией.
- Скрипт (стандартная библиотека Python, работает и при запущенном backend, учитывает WAL):
  ```bash
  python scripts/backup.py                 # копия в backups/partyquiz-YYYYMMDD-HHMMSS/
  python scripts/backup.py --keep 14       # хранить 14 последних копий
  python scripts/backup.py --output-dir /mnt/backups --no-media
  ```
  В каталоге копии лежат `partyquiz.db` (создаётся через `sqlite3.backup()`), `media/` и `manifest.json`.
- Для контейнера: `docker compose stop backend` → `python scripts/backup.py` → `docker compose start backend` (либо запуск скрипта с `--data-dir ./data` без остановки).
- Восстановление: остановить backend (`docker compose stop backend`), заменить `data/partyquiz.db` и `data/media/` содержимым копии, запустить (`docker compose start backend`).

## Переменные окружения

См. `.env.example`. Секреты не хранятся в репозитории. Для продакшена обязательно задайте `ADMIN_TOKEN`, `BOT_API_SECRET`, `BOT_TOKEN`. В Docker Compose переменные `DATABASE_URL`, `MEDIA_DIR`, `SEED_DIR` и `BACKEND_BASE_URL` для бота подставляются автоматически под контейнерную сеть.

LLM (опционально): `LLM_BASE_URL` (по умолчанию `https://api.deepseek.com`), `LLM_API_KEY`, `LLM_MODEL` (по умолчанию `deepseek-flash`), `LLM_THINKING=false` (отключает рассуждения, включает JSON-режим). Резервная LLM задаётся `LLM_FALLBACK_API_KEY` и опционально `LLM_FALLBACK_BASE_URL`/`LLM_FALLBACK_MODEL` (например, OpenRouter `https://openrouter.ai/api/v1` + `openrouter/free`). Цепочка: основная LLM → резервная LLM → локальный словарь и ответы других участников.

## Проверка после деплоя

1. `GET /api/config` возвращает `admin_required: true` (если задан `ADMIN_TOKEN`).
2. Открыть `/admin`, собрать раунд, открыть `/screen/:code` и `/host/:code` — в DevTools Network WebSocket `/ws/:code` в статусе `101 Switching Protocols` (по HTTPS — `wss://`).
3. Подключить 2–3 телефона по QR-коду, ответить на вопрос и убедиться, что очки и таймер синхронизируются.
