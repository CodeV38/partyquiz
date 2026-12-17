# DEPLOYMENT.md — развёртывание PartyQuiz

## Локальный запуск

1. Скопируйте `.env.example` в `.env`, при необходимости заполните `BOT_API_SECRET`, `BOT_TOKEN`, `BOT_USERNAME`, `ADMIN_TOKEN`.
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

```bash
docker compose up --build -d
```

Сервисы:
- `backend` — FastAPI/Uvicorn на 8000, volume `./data:/app/data`, healthcheck `/health`.
- `frontend` — собранный SPA, раздаётся Nginx на 80 и проксирует `/api`, `/media`, `/ws` на backend.
- `bot` — Telegram-бот (запускается, только если задан `BOT_TOKEN`).

Для продакшена поставьте перед Nginx/Caddy TLS-сертификат, чтобы WebSocket работал по `wss://`. Проверьте CORS и `FRONTEND_BASE_URL`.

## Резервное копирование

- SQLite-файл `data/partyquiz.db` и `data/media/` — копировать вместе перед обновлением/миграцией.
- Пример: `python scripts/backup.py` (см. `scripts/backup.py`) или `sqlite3 data/partyquiz.db ".backup 'backup.db'"` при остановленном backend.
- Восстановление: остановить backend, заменить файл БД и каталог media, запустить backend.

## Переменные окружения

См. `.env.example`. Секреты не хранятся в репозитории. Для продакшена обязательно задайте `ADMIN_TOKEN`, `BOT_API_SECRET`, `BOT_TOKEN`.
