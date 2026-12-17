# WEBSOCKET_PROTOCOL.md — протокол WebSocket PartyQuiz

## Подключение

```text
WS /ws/{roomCode}?role=screen|host|player&token=<token>
```

| Роль | Токен | Возможности |
|---|---|---|
| `screen` | не нужен | только просмотр состояния (телевизор/проектор) |
| `host` | `host_token` из `POST /api/rooms` | управление игрой |
| `player` | `player_token` из `POST /api/rooms/{code}/players` | ответы и BUZZ |

Сервер при подключении проверяет комнату и токен, отправляет текущее `room_state` и рассылает обновления всем участникам комнаты. Чужие сессии и токены не передаются.

## Формат сообщений

Клиент → сервер:

```json
{"type": "submit_answer", "question_instance_id": "uuid", "selected_option_index": 2}
{"type": "press_buzzer", "question_instance_id": "uuid"}
{"type": "host_start_game"}
{"type": "host_show_question"}
{"type": "host_reveal"}
{"type": "host_judge_buzzer", "correct": true}
{"type": "host_next"}
{"type": "host_pause"}
{"type": "host_resume"}
{"type": "host_finish"}
{"type": "ping"}
```

Сервер → клиент:

- `room_state` — полный снимок состояния, персонализированный под зрителя:
  ```json
  {
    "type": "room_state",
    "state": {
      "code": "ABCDE",
      "title": "Пятничный квиз",
      "mode": "solo",
      "status": "playing",
      "phase": "ANSWERING",
      "version": 12,
      "server_now_ms": 1730000000000,
      "round": {"index": 0, "total": 1, "title": "Общие знания", "category": "general"},
      "question": {
        "id": 7,
        "instance_id": "uuid",
        "number": 1,
        "total": 5,
        "text": "Вопрос",
        "question_type": "multiple_choice",
        "media_type": "none",
        "media_url": null,
        "options": ["A", "B", "C", "D"],
        "time_limit_sec": 20,
        "points": 1000,
        "is_personal": false,
        "correct_option_index": null,
        "correct_answer_text": null
      },
      "timer": {"started_at_ms": 0, "deadline_at_ms": 0, "remaining_ms": 12000, "frozen": false},
      "buzzer": {"winner_id": null, "winner_name": null, "failed_player_ids": [], "can_buzz": false},
      "players": [{"id": 1, "name": "Аня", "score": 0, "team_id": null, "is_connected": true}],
      "teams": [],
      "leaderboard": [{"rank": 1, "id": 1, "name": "Аня", "score": 0}],
      "answered_count": 0,
      "answered_player_ids": [],
      "results": null,
      "can": {"answer": true, "buzz": false, "is_observer": false, "host": false}
    }
  }
  ```
- `error` — `{"type": "error", "message": "..."}`
- `pong` — ответ на `ping`
- Уведомления о событиях: `player_joined`, `buzzer_locked`, `question_revealed`, `leaderboard_updated`, `game_finished` (клиент может ориентироваться только на `room_state`, уведомления нужны для эффектов).

## Приватность и защита

- `correct_option_index` и `correct_answer_text` равны `null` до фазы `REVEAL` для экрана и игроков. Исключение — роль `host` в фазе `BUZZER_LOCKED`: ведущему приватно показывается правильный ответ, чтобы засчитать или отклонить устный ответ.
- `selected_option_index` других игроков не отправляется до `REVEAL`; в `REVEAL` в `results` показываются результаты ответов.
- Сырые ответы анкет не попадают в WebSocket никогда — только сгенерированные вопросы.
- Все действия ведущего требуют роль `host` (проверено токеном при подключении).
- Сервер отклоняет неизвестные типы сообщений, слишком большие сообщения (>16 КБ), неверный `question_instance_id` и команды, недопустимые в текущей фазе.
- `state.version` увеличивается при каждом изменении; клиенты могут отбрасывать устаревшие снимки.
- Для восстановления после разрыва клиент просто переподключается с тем же токеном и получает актуальный `room_state`.
