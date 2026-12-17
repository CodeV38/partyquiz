# TESTING.md — тестирование PartyQuiz

## Backend

```bash
cd backend
pytest -q
```

Покрывается:
- `game_engine`: фазы, `multiple_choice`, `speed_choice`, `buzzer` (один победитель при одновременных нажатиях), таймаут, пауза/восстановление, защита от повторных и запоздалых ответов, наблюдатель в личном вопросе.
- `question_generator`: подбор дистракторов из чужих ответов, дедупликация, fallback, 4 варианта, правильный индекс.
- `siq_importer`: разбор `content.xml`, импорт медиа, защита от Zip Slip и лимитов, отчёт о пропусках.
- API: создание комнаты, вход игрока, сборка раунда, банк вопросов, bot API с секретом.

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
