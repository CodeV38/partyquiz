# TESTING.md — тестирование PartyQuiz

## Backend

```bash
cd backend
pytest -q
```

Покрывается (53 теста в `backend/tests/`):
- `test_game_engine.py` — `game_engine`: фазы, `multiple_choice`, бонус `speed_choice`, `buzzer` (один победитель при одновременных нажатиях, неверный→верный вердикт, блокировка команды), приватность до `reveal` (в `BUZZER_LOCKED` ответ видит только ведущий), таймаут и сохранение состояния, пауза/восстановление после перезапуска, защита от повторных и запоздалых ответов, наблюдатель в личном вопросе, `times_played` и `question_history`.
- `test_question_generator.py` — подбор дистракторов из чужих ответов, дедупликация, fallback, 4 варианта, правильный индекс, детерминированность.
- `test_siq_importer.py` — разбор `content.xml`, импорт медиа, защита от Zip Slip и лимитов, отчёт о пропусках.
- `test_pack_importers.py` — JSON/CSV (включая cp1251 и разделитель `;`), валидация buzzer.
- `test_api.py` — комнаты, вход (в том числе кириллические дубли имён), команды, bot API с `X-Bot-Secret` (401/503), анкеты и привязка Telegram, банк вопросов (CRUD, фильтры, поиск по кириллице, `ADMIN_TOKEN`), импорт JSON/CSV/`.siq`, медиа, музыка (мок iTunes), сборка раундов и личный раунд.

Дополнительно вручную/скриптом проверяются:
- сквозной e2e по реальным REST + WebSocket (соло: все 3 механики, музыкальный и личный раунды; команды: MC + BUZZ);
- `python scripts/backup.py --output-dir <temp>` — целостность копии SQLite (`pragma integrity_check`), наличие медиа и ротация `--keep`;
- `docker compose up --build -d` + `HTTP_PORT` — доступность SPA, `/api`, `/media` и WebSocket `/ws/` через Nginx.

## Frontend

```bash
cd frontend
npm run build
```

## E2E / визуальный QA

Через Playwright MCP (см. `.agents/skills/layout-qa-playwright/SKILL.md`):
- Desktop `1440x900`: `/`, `/screen/:code`, `/host/:code`, `/admin`, `/results/:code`.
- Mobile `390x844`: `/`, `/play/:code`, `/host/:code`.
- Сценарий: создать комнату → собрать раунд из seed-вопросов → подключить экран, пульт и 4 изолированных игрока → запустить вопрос → ответить → reveal → лидерборд → финал. Проверить 0 `console.error`, 0 `4xx/5xx` для штатных действий, отсутствие горизонтального скролла.

## Нагрузка

Цель: 1 ведущий + 30 игроков, задержка BUZZ p95 < 150 мс в локальной сети. Для нагрузочного теста можно использовать несколько WebSocket-клиентов и фиксировать `buzzer_winner_at` / `reaction_ms`.
