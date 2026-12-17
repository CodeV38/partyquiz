# GAME_ENGINE.md — игровой движок PartyQuiz

Сервер — единственный источник истины: фазы, таймеры, очки, BUZZ и восстановление состояния.

## Фазы комнаты

```text
LOBBY
  → QUESTION_PREVIEW        (вопрос показан, ответы ещё закрыты)
  → ANSWERING               (идёт серверный таймер; для buzzer доступна кнопка BUZZ)
      → BUZZER_LOCKED       (только для buzzer: первый нажавший ждёт вердикта ведущего)
      → REVEAL              (правильный ответ и результаты показаны)
  → ROUND_RESULTS           (итоги раунда)
  → QUESTION_PREVIEW        (следующий вопрос / следующий раунд)
  → FINISHED                (финальный подиум)

В любой игровой фазе, кроме LOBBY и FINISHED:
  PAUSED → возврат в предыдущую фазу
  CANCELLED (досрочное завершение)
```

Комната (`rooms.status`) хранит общий статус: `lobby | playing | finished`. Текущая фаза вопроса хранится в `rooms.state_json` (`phase`), чтобы не путать её со статусом комнаты.

## Действия ведущего (только с host_token)

| Действие | Из фазы | Результат |
|---|---|---|
| `host_start_game` | LOBBY | создаётся `game_sessions`, первый вопрос → `QUESTION_PREVIEW` |
| `host_show_question` | QUESTION_PREVIEW | → `ANSWERING`, фиксируется `question_started_at_ms` и `deadline_at_ms` |
| `host_reveal` | QUESTION_PREVIEW / ANSWERING / BUZZER_LOCKED | → `REVEAL`, таймер остановлен |
| `host_judge_buzzer` (`correct`) | BUZZER_LOCKED | верно: очки победителю и `REVEAL`; неверно: победитель в failed, возврат в `ANSWERING` с остатком времени |
| `host_next` | REVEAL / ROUND_RESULTS | следующий вопрос → `QUESTION_PREVIEW`; конец раунда → `ROUND_RESULTS`; конец игры → `FINISHED` |
| `host_pause` | QUESTION_PREVIEW / ANSWERING / BUZZER_LOCKED / REVEAL / ROUND_RESULTS | → `PAUSED` с сохранением остатка времени |
| `host_resume` | PAUSED | возврат в сохранённую фазу; таймер пересчитывается |
| `host_finish` | любая игровая | → `FINISHED` (досрочное завершение) |

## Действия игроков

- `submit_answer` — только в фазе `ANSWERING` для `multiple_choice` / `speed_choice`, только для текущего `question_instance_id`, только один раз с игрока (в командном режиме — один раз с команды).
- `press_buzzer` — только в фазе `ANSWERING` для `buzzer`, только если игрок не наблюдатель, не входит в failed и ещё не нажимал. Первый вызов под `asyncio.Lock` комнаты выигрывает и переводит фазу в `BUZZER_LOCKED`.

## Инварианты

- Все изменения состояния комнаты выполняются под `asyncio.Lock`, отдельным для каждой комнаты.
- Каждый вопрос имеет `question_instance_id`; команды со старым идентификатором отклоняются.
- `question_started_at_ms`, `deadline_at_ms` и время BUZZ хранятся на сервере в UTC/epoch ms; клиентское время не используется.
- Ответы не меняют счёт дважды; `answers` имеет уникальность `(question_id, player_id)`.
- Правильный ответ не сериализуется клиентам до фазы `REVEAL`.
- При `allow_self_answer=false` владелец анкеты на своём вопросе — наблюдатель.
- При входе в `QUESTION_PREVIEW` для вопроса из `question_bank` увеличиваются `times_played`, `last_played_at` и добавляется запись в `question_history`.
- Таймаут `ANSWERING` автоматически переводит комнату в `REVEAL` (через фоновую задачу движка).
- В `BUZZER_LOCKED` таймер заморожен на `remaining_ms_at_lock`.

## Восстановление после перезапуска сервера

1. При старте приложения комнаты в `playing` с активной фазой переводятся в `PAUSED` (`paused_from_phase`, `paused_remaining_ms`).
2. Ведущий нажимает «Продолжить» → `host_resume`: фаза восстанавливается, при необходимости пересчитывается дедлайн и создаётся новая задача таймера.
3. Ответы, очки и история уже сохранены в SQLite; текущий вопрос восстанавливается по `round_index` / `question_index` / `current_question_id`.

## Подсчёт очков

См. `docs/GAME_RULES.md`. За каждое начисление пишется `score_events`, значимые переходы — в `game_events`.
