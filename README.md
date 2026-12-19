# PartyQuiz 🎉

PartyQuiz — веб-платформа для живых квиз-игр для компании. Ведущий открывает экран на телевизоре или ноутбуке, а игроки подключаются со смартфонов по QR-коду или коду комнаты — без установки приложений. Поддерживаются соло- и командный режимы, три игровые механики, база вопросов с конструктором раундов, импорт паков `.siq`, музыка из iTunes, опциональная AI-генерация, **секретный личный раунд** на основе анкет (из Telegram-бота или **веб-анкеты без Telegram**), финальные номинации и вопрос **«Ва-банк»**.

![PartyQuiz — пульт ведущего с QR-кодом и экран входа игрока](docs/preview.png)

<details>
<summary>Отдельные скриншоты (1440×900 и 390×844)</summary>

| Пульт ведущего — лобби (1440×900) | Вход игрока (390×844) |
|---|---|
| ![Пульт ведущего — лобби](docs/screenshots/host-lobby.png) | ![Вход в игру на смартфоне](docs/screenshots/player-join.png) |

</details>

## Как попробовать v1.2.0

1. На главной нажмите **«Репетиция с ботами»**. Из админки можно перейти по ссылке «На главную». Отдельная комната получит три виртуальных игрока и четыре пробных вопроса. Они не меняют счётчик сыгранных вопросов в банке. Можно пригласить и людей до начала игры.
2. Откройте **«Экран»** на телевизоре и нажмите **«Включить звук»**. Прозвучат сигналы запуска, последних пяти секунд, BUZZ, раскрытия ответа и финала. На телефоне игрока есть отдельная кнопка звука. После перезагрузки ТВ звук нужно включить заново.
3. На компьютере в лобби пульта нажмите **«Подключить телефон»**. Отсканируйте закрытый QR-код телефоном ведущего в той же сети. При локальном запуске используйте адрес компьютера в Wi-Fi или настройте `FRONTEND_BASE_URL`. Для Windows можно использовать `start.bat`.
4. Нажмите **«Начать игру»**, затем **«Запустить вопрос»**. Попробуйте обычный выбор, ответ на скорость, вердикт BUZZ и «Ва-банк». Боты отвечают с интервалом 1,25 секунды и ставят половину своего счёта.

Код пульта действует две минуты и погашается после первого входа. Создание нового кода отменяет предыдущий. Подключённый телефон сохраняет доступ к комнате в браузере. Для подключения ещё одного телефона во время вопроса поставьте игру на паузу. Не выводите QR-код пульта на общий экран.

### Подключение телевизора по Wi-Fi

Кнопка «Экран» в админке и на пульте открывает выбор способа показа. Телевизор с браузером может открыть ссылку из раздела Smart TV по Wi-Fi, если он находится в одной сети с компьютером. При запуске через `start.bat` адрес сети подставляется автоматически. Для телевизоров с Google Cast откройте экран для трансляции и выберите передачу вкладки в Chrome. Для Miracast подключитесь через Win + K и перенесите окно игры на расширенный дисплей. В браузерах, поддерживающих Presentation API, также доступна кнопка выбора телевизора. Доступность устройств зависит от браузера, сети и модели ТВ.

### Вопросы от игроков

В обычной комнате после входа по QR-коду участник может прислать до десяти собственных вопросов с правильными ответами или пропустить заполнение. В конструкторе игры и на пульте ведущий открывает блок «Вопросы от игроков», выбирает предложения и собирает отдельный BUZZ-раунд. Автор своего вопроса в этом раунде наблюдает. До раскрытия правильные ответы доступны только ведущему и автору предложения. В админке есть отдельная кнопка «Подключить пульт к телефону» для одноразового QR-кода.

Если игра запущена в Docker и исходный код изменился, образы нужно пересобрать (`docker compose build backend frontend`) и затем обновить контейнеры (`docker compose up -d backend frontend`).

## Что нового в v1.1.0

- **Веб-анкета без Telegram** — страница `/survey/:roomCode` для игроков и блок «Веб-анкета (без Telegram)» с QR-кодом и ссылкой в админке: личный раунд можно собрать, даже если у игроков нет Telegram.
- **«Ва-банк»** — финальный вопрос со ставкой: до показа текста игроки видят только тему и ставят от 0 до своего баланса.
- **Финальные номинации** — «Самый быстрый палец», «Снайпер», «Лучший друг» и «Марафонец» на экране финала `/host` под пьедесталом.
- **`start.bat` для Windows** — запуск по Wi‑Fi одним двойным кликом: мастер `.env`, автоопределение локального IP, `docker compose up -d` и открытие админки в браузере.

## Ключевые возможности

- **Вход по QR-коду с телефона** — QR-коды строятся от текущего адреса страницы (`window.location.origin`), поэтому работают на `localhost`, по локальному IP в Wi‑Fi и на боевом домене без пересборки фронтенда. Также можно войти по коду комнаты.
- **Режимы solo и team** — игроки играют индивидуально или объединяются в команды; лидерборд и подиум с конфетти.
- **Финальные номинации** — на финале `/host` под пьедесталом показываются карточки номинаций (только при наличии данных): «Самый быстрый палец» (минимальное среднее время верного ответа), «Снайпер» (самая длинная серия верных ответов подряд), «Лучший друг» (больше всех верных ответов в личном раунде) и «Марафонец» (больше всех данных ответов).
- **Три механики ответов**:
  - `multiple_choice` — классический выбор из 4 вариантов (20 с, 1000 очков);
  - `speed_choice` — выбор на скорость: чем раньше верный ответ, тем больше очков (15 с, 1000 очков);
  - `buzzer` — «кто быстрее нажал, тот отвечает»: время нажатия фиксируется строго на сервере (UTC + `asyncio.Lock`), ведущий отмечает «верно/неверно» (30 с, 1500 очков).
- **«Ва-банк» (финальная ставка)** — флаг `is_wager` у вопросов с выбором ответа и на скорость (включается в `/admin/bank`; для `buzzer` недоступен). В фазе `QUESTION_PREVIEW` игроки видят только тему вопроса и ставят от 0 до текущего баланса (при 0 очков доступна ставка 0), а текст, варианты и медиа скрыты от игроков и экрана до показа вопроса. Верный ответ прибавляет ставку к счёту, неверный — вычитает; не сделавшие ставку получают 0. Ставка проверяется на сервере. Ведущий видит текст вопроса и прогресс ставок (`submitted_count/total`).
- **Личный раунд через Telegram-бота** — бот собирает анкеты участников (14 личных вопросов), backend строит вопросы вида «Любимая игра Ани?». Правильный ответ — ответ владельца анкеты; дистракторы берутся из обезличенного LLM-батча, затем из ответов других участников, затем из встроенного словаря. До фазы `reveal` правильные ответы и чужие анкеты не раскрываются.
- **Веб-анкета без Telegram** — `GET/POST /api/rooms/{code}/survey` и mobile-first страница `/survey/:roomCode`: игрок вводит имя и отвечает на 14 вопросов анкеты прямо в браузере телефона. Ответы хранятся в `survey_responses` с синтетическим `telegram_user_id` по `client_id` устройства; пока комната в лобби, ответы можно менять (повторный POST перезаписывает их). В `/admin/builder` есть блок «Веб-анкета (без Telegram)» с QR-кодом и копируемой ссылкой; при отсутствии Telegram-бота QR веб-анкеты показывается и в лобби `/screen`. Личный раунд общий для веба и Telegram и сопоставляет анкету с игроком по имени.
- **База вопросов и конструктор раундов** — `/admin/bank` для управления банком вопросов и `/admin/builder` для сборки раундов: вручную или случайно по фильтрам (категория, сложность, тип) с защитой от повторов — уже использованные в комнате вопросы исключаются, а опция `exclude_played` оставляет только никогда не сыгранные (`times_played == 0`). При первом запуске загружаются 30 стартовых вопросов по фильмам, мультфильмам, сериалам, музыке и общим знаниям.
- **Импорт `.siq`-паков** — загрузка паков «Своей игры» (ZIP/XML) с защитой от Zip Slip, проверкой размеров архива и числа файлов; также доступны импорт JSON/CSV и загрузка медиа.
- **Поиск музыки через iTunes Search API** — подбор треков для музыкальных вопросов (`GET /api/bank/music-search`).
- **AI-генерация паков** — генерация вопросов по теме через OpenAI-совместимую LLM (`POST /api/bank/generate-ai`) с валидацией и авто-нормализацией. Опционально: без ключа возвращает понятную ошибку 400.
- **LLM-клиент с fallback-цепочкой** — основная LLM → резервная LLM (если задан `LLM_FALLBACK_API_KEY`) → локальный словарь и ответы других игроков. Поддерживаются DeepSeek (`thinking`) и OpenRouter (`reasoning.enabled`), для остальных OpenAI-совместимых API — без вендорских параметров; запросы всегда в JSON-режиме.
- **Обезличенные дистракторы** — в LLM уходит один батч-запрос только с `id`, категорией и текстом правильного ответа; имена участников и шаблоны вопросов в модель не передаются.
- **Опциональный Telegram-бот** — при пустом или заглушечном `BOT_TOKEN` бот пишет в лог `Telegram bot disabled: BOT_TOKEN not set` и корректно завершается с кодом 0, поэтому Docker не перезапускает контейнер по кругу.
- **Единый Docker Compose** — backend, frontend/Nginx (проксирует `/api`, `/media`, `/ws`) и бот; наружу публикуется только `${HTTP_PORT:-80}`.

## Стек технологий

| Слой | Технологии |
|---|---|
| Backend | Python 3.11+, FastAPI, Uvicorn, WebSockets, SQLAlchemy 2.x, SQLite (`aiosqlite`), `httpx`, `pydantic-settings` |
| Frontend | Node.js 20+, Vite 6, React 18, TypeScript, Tailwind CSS v4, `framer-motion`, `lucide-react`, `qrcode.react`, `canvas-confetti`, `react-router-dom` |
| Telegram-бот | Python 3.11+, `aiogram` 3.x, `httpx`, `python-dotenv` (отдельный процесс, общается с backend по REST API) |
| LLM (опционально) | OpenAI-совместимый API: DeepSeek напрямую или OpenRouter, с резервным эндпоинтом |
| Инфраструктура | Docker Compose, Nginx (раздача SPA и reverse proxy), SQLite-файл и медиа в `./data` |

## Настройка `.env`

Скопируйте `.env.example` в `.env` и заполните значения. Файл `.env`, локальная БД `data/*.db`, медиа `data/media/`, `node_modules/`, `.venv/`, `__pycache__/` и `dist/` исключены из git через `.gitignore`. Секреты храните только в `.env`. Для Docker Compose `.env` обязателен: сервисы `backend` и `bot` читают его через `env_file`.

| Переменная | Назначение | Значение по умолчанию / пример |
|---|---|---|
| `DATABASE_URL` | Подключение к SQLite | `sqlite+aiosqlite:///../data/partyquiz.db` |
| `FRONTEND_BASE_URL` | Публичный адрес фронтенда для ссылок бота (и URL в QR веб-анкеты); `start.bat` обновляет его на `http://<Wi‑Fi-IP>:<HTTP_PORT>` | `http://localhost:5173` (dev), `http://localhost` (Docker), `https://quiz.example.com` (прод) |
| `ADMIN_TOKEN` | Токен админ-API (`X-Admin-Token`) | пусто — только для локальной разработки; в продакшене задайте длинный случайный токен |
| `BOT_API_SECRET` | Секрет запросов `/api/bot/*` (`X-Bot-Secret`) | `change_me_bot_api_secret` (замените) |
| `BOT_TOKEN` | Токен Telegram-бота от `@BotFather` | пусто — бот не запускается |
| `BOT_USERNAME` | Имя бота без `@` для QR-ссылки `t.me/<bot>?start=room_<code>` | пусто |
| `BACKEND_BASE_URL` | Адрес backend для бота | `http://127.0.0.1:8000` (в Compose переопределяется на `http://backend:8000`) |
| `LLM_BASE_URL` | Базовый URL OpenAI-совместимого API | `https://api.deepseek.com` |
| `LLM_API_KEY` | Ключ основной LLM | пусто — работа полностью без ИИ |
| `LLM_MODEL` | Модель основной LLM | `deepseek-flash` |
| `LLM_THINKING` | `true` — включить рассуждения, `false` — отключить и использовать быстрый JSON-режим | `false` |
| `LLM_FALLBACK_BASE_URL` | URL резервной LLM | пусто — берётся `LLM_BASE_URL` |
| `LLM_FALLBACK_API_KEY` | Ключ резервной LLM (если задан — резерв включён) | пусто |
| `LLM_FALLBACK_MODEL` | Модель резервной LLM | пусто — для OpenRouter `openrouter/free`, для DeepSeek `deepseek-flash` |
| `MEDIA_DIR` | Каталог загруженных медиа | `data/media` (в Compose — `/app/data/media`) |
| `SEED_DIR` | Каталог сид-файлов (`survey_questions.json`, `general_questions.json`) | `data` (в Compose — `/app/seeds`) |
| `MAX_UPLOAD_MB` | Максимальный размер одного загружаемого файла | `25` |
| `MAX_SIQ_UNPACKED_MB` | Лимит распакованного `.siq` | `200` |
| `MAX_SIQ_FILES` | Лимит числа файлов в `.siq` | `500` |
| `HTTP_PORT` | Внешний порт frontend/Nginx в Docker Compose (пробрасывается на 80 контейнера); `start.bat` использует его в адресе `http://<Wi‑Fi-IP>:<HTTP_PORT>` | `80` |

### Варианты подключения ИИ

ИИ полностью опционален: без `LLM_API_KEY` работают игра, личный раунд, импорт и бот, а AI-генератор паков вернёт ошибку 400. Цепочка вызовов: **основная LLM → резервная LLM (если задан `LLM_FALLBACK_API_KEY`) → локальный словарь и ответы других участников**.

<details>
<summary><b>Вариант A: DeepSeek напрямую (deepseek-flash, без рассуждений) — основной рекомендуемый</b></summary>

Получите API-ключ в кабинете DeepSeek и укажите в `.env`:

```env
LLM_BASE_URL=https://api.deepseek.com
LLM_API_KEY=sk-...
LLM_MODEL=deepseek-flash
LLM_THINKING=false
# Резерв не обязателен
LLM_FALLBACK_BASE_URL=
LLM_FALLBACK_API_KEY=
LLM_FALLBACK_MODEL=
```

При `LLM_THINKING=false` клиент отправляет `thinking: {"type": "disabled"}` и `response_format: {"type": "json_object"}` — ответы приходят быстро, без цепочки рассуждений. Доступные модели: `deepseek-flash` (по умолчанию) и `deepseek-v4-pro`. Для включения рассуждений установите `LLM_THINKING=true`.

</details>

<details>
<summary><b>Вариант B: бесплатные модели через OpenRouter — google/gemma-4-31b-it:free + резерв openrouter/free</b></summary>

Зарегистрируйтесь на OpenRouter, создайте API-ключ и используйте OpenRouter как основного провайдера с бесплатной моделью и авто-роутером `openrouter/free` в резерве:

```env
LLM_BASE_URL=https://openrouter.ai/api/v1
LLM_API_KEY=sk-or-v1-...
LLM_MODEL=google/gemma-4-31b-it:free
LLM_THINKING=false

LLM_FALLBACK_BASE_URL=https://openrouter.ai/api/v1
LLM_FALLBACK_API_KEY=sk-or-v1-...
LLM_FALLBACK_MODEL=openrouter/free
```

Для OpenRouter клиент отправляет `reasoning: {"enabled": false}` (при `LLM_THINKING=false`) и `response_format: {"type": "json_object"}`. Если оставить `LLM_FALLBACK_MODEL` пустым, для OpenRouter модель определится автоматически как `openrouter/free`.

Эту же пару можно использовать как резерв для DeepSeek: основной блок оставьте с DeepSeek, а в `LLM_FALLBACK_*` укажите OpenRouter.

> **Обезличенные промпты и Privacy.** PartyQuiz не отправляет в LLM имена участников и шаблоны вопросов: для дистракторов личного раунда уходят только `id`, категория и текст правильного ответа одним батчем, а AI-генератор паков передаёт только тему и параметры запроса. При этом бесплатные модели OpenRouter могут логировать или использовать запросы по правилам OpenRouter и выбранного провайдера — проверьте настройки **Privacy** в кабинете OpenRouter (в частности, обучение на ваших данных) перед использованием на реальных анкетах.

</details>

<details>
<summary><b>Вариант C: работа полностью без ИИ (дистракторы из ответов участников и словаря)</b></summary>

Оставьте ключи пустыми:

```env
LLM_API_KEY=
LLM_FALLBACK_API_KEY=
```

Что происходит без ИИ:

- дистракторы личного раунда собираются локально: сначала ответы других участников на тот же вопрос (без дублей), затем встроенный словарь по категории;
- `POST /api/bank/generate-ai` возвращает HTTP 400 с сообщением `LLM_API_KEY не настроен в .env`;
- остальные функции (комнаты, раунды, импорт `.siq`/JSON/CSV, поиск музыки, Telegram-бот, игра) работают полностью.

</details>

## Варианты запуска

### Быстрый старт на Windows по Wi‑Fi (`start.bat`)

Самый простой способ запустить игру на ноутбуке с Windows для компании в одной Wi‑Fi-сети:

1. Установите и запустите **Docker Desktop** (движок Docker должен работать).
2. Дважды кликните `start.bat` в корне проекта.
3. Если файла `.env` ещё нет, откроется мастер настройки: он спросит `BOT_TOKEN` (от `@BotFather`), `BOT_USERNAME` и `LLM_API_KEY` — любое необязательное поле можно пропустить, нажав Enter; `BOT_API_SECRET` сгенерируется случайно, остальные значения возьмутся из `.env.example`.
4. Скрипт сам определит IPv4-адрес Wi‑Fi-адаптера (исключая `127.0.0.1` и виртуальные адаптеры вроде Hyper-V, WSL, VMware и VPN), прочитает порт `HTTP_PORT` из `.env` / `docker-compose.yml` (по умолчанию `80`), пропишет `FRONTEND_BASE_URL=http://<IP>:<PORT>` в `.env`, выполнит `docker compose up -d`, дождётся ответа сервера и откроет в браузере `http://<IP>:<PORT>/admin`.
5. Телефоны в той же Wi‑Fi-сети открывают `http://<IP>:<PORT>/` (или сканируют QR-код на экране/пульте ведущего). При первом запуске разрешите входящие подключения для порта в брандмауэре Windows.

Полезно знать:

- `start.bat` — это UTF-8 (без BOM) с CRLF и `chcp 65001`; PowerShell-хелпер лежит в `scripts/windows_start_helpers.ps1`.
- Если Docker не установлен или движок не запущен, скрипт покажет понятную ошибку и не станет менять `.env`.
- Для автоматического запуска без паузы в конце используйте `start.bat --no-pause`.
- `.env` создаётся локально и не попадает в git. Для недоверенных сетей задайте `ADMIN_TOKEN` вручную.
- Адрес в `.env` обновляется при каждом запуске под текущий IP ноутбука; если IP сменился, просто запустите `start.bat` снова.

### Вариант 1: Docker Compose (рекомендуется)

Наружу публикуется только frontend/Nginx на порту `${HTTP_PORT:-80}`; backend доступен внутри сети Compose на `backend:8000` (наружу не проброшен), бот общается с backend по `http://backend:8000`.

1. Скопируйте `.env.example` в `.env` и при необходимости отредактируйте. Для локального запуска в Docker укажите `FRONTEND_BASE_URL=http://localhost` (или `http://<IP-ноутбука>` для игры по Wi‑Fi).
2. Соберите и запустите:

   ```bash
   docker compose up --build -d
   # если 80-й порт занят:
   HTTP_PORT=8080 docker compose up --build -d
   # PowerShell: $env:HTTP_PORT=8080; docker compose up --build -d
   ```

3. Откройте `http://localhost` (или `http://localhost:8080`), проверьте `docker compose ps` — сервис `backend` должен быть `healthy`.

> **Важно:** после изменения `.env` пересоздайте контейнеры, чтобы они подхватили новые значения:
>
> ```bash
> docker compose up -d --force-recreate
> ```

Проверка API: `curl http://localhost/api/config` и `curl http://localhost/health`.

### Вариант 2: игра с телефонов в локальной Wi‑Fi сети

1. Убедитесь, что ноутбук и телефоны подключены к одной Wi‑Fi-сети.
2. Узнайте локальный IPv4-адрес ноутбука: `ipconfig` (Windows) или `ip addr` / `ifconfig` (Linux/macOS), например `192.168.1.42`.
3. Замените `localhost` на этот IP:
   - **Docker:** в `.env` укажите `FRONTEND_BASE_URL=http://192.168.1.42` (и при необходимости `HTTP_PORT=80`), выполните `docker compose up -d --force-recreate`, затем откройте на ноутбуке `http://192.168.1.42`.
   - **Локальная разработка:** backend на `0.0.0.0:8000`, frontend `npm run dev -- --host`, открывайте `http://192.168.1.42:5173` (Vite проксирует `/api`, `/media`, `/ws` на backend). В `.env` укажите `FRONTEND_BASE_URL=http://192.168.1.42:5173`.
4. Разрешите входящие подключения к порту в брандмауэре ОС (на Windows — при первом запуске подтвердите доступ в диалоге брандмауэра или создайте правило для порта 80 / 5173).
5. Открывайте `/screen/<код>` или `/host/<код>` по IP-адресу, а не по `localhost`, — тогда QR-коды автоматически будут вести на `http://192.168.1.42/...` и телефоны смогут подключиться.

### Вариант 3: локальный запуск для разработки без Docker

Требования: Python 3.11+, Node.js 20+.

1. **`.env`:** скопируйте `.env.example` в `.env`. Для локальной разработки:

   ```env
   FRONTEND_BASE_URL=http://localhost:5173
   BACKEND_BASE_URL=http://127.0.0.1:8000
   ```

2. **Backend** (из корня проекта, порт `8000`):

   ```bash
   cd backend
   python -m venv .venv
   .venv\Scripts\activate        # Linux/macOS: source .venv/bin/activate
   pip install -r requirements.txt
   uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
   ```

   При первом запуске автоматически создаётся SQLite-база в `data/partyquiz.db`, загружаются 14 вопросов анкеты и 30 стартовых вопросов.

3. **Frontend** (новый терминал, порт `5173`):

   ```bash
   cd frontend
   npm install
   npm run dev -- --host
   ```

   Dev-сервер доступен на `http://localhost:5173` и проксирует `/api`, `/media`, `/ws` на `http://127.0.0.1:8000`.

4. **Telegram-бот** (опционально, новый терминал):

   ```bash
   cd bot
   python -m venv .venv
   .venv\Scripts\activate        # Linux/macOS: source .venv/bin/activate
   pip install -r requirements.txt
   python main.py
   ```

   Задайте в `.env` `BOT_TOKEN`, `BOT_USERNAME` и `BOT_API_SECRET` (тот же, что у backend). Без `BOT_TOKEN` бот завершится с сообщением `Telegram bot disabled: BOT_TOKEN not set`.

После запуска: `/` → «Создать игру» → `/admin/builder` (соберите раунды) → `/screen/:roomCode` (ТВ-экран) и `/host/:roomCode` (пульт ведущего) → игроки сканируют QR и заходят на `/play/:roomCode`.

### Вариант 4: деплой на VPS с доменом и reverse proxy (HTTPS + WSS)

1. Направьте DNS домена (например, `quiz.example.com`) на IP сервера и откройте порты 80 и 443.
2. Создайте `.env` из `.env.example` и заполните:

   ```env
   FRONTEND_BASE_URL=https://quiz.example.com
   ADMIN_TOKEN=<длинный случайный токен>
   BOT_API_SECRET=<длинный случайный секрет>
   BOT_TOKEN=<токен от @BotFather>
   BOT_USERNAME=<имя бота без @>
   BACKEND_BASE_URL=http://backend:8000
   LLM_API_KEY=<ключ DeepSeek или OpenRouter>   # опционально
   ```

3. Запустите контейнеры:

   ```bash
   docker compose up --build -d
   ```

   Внешний порт frontend/Nginx задаётся `HTTP_PORT` (по умолчанию `80`); для боевого режима удобно поставить `HTTP_PORT=8080` и не публиковать его наружу.

4. Поставьте перед контейнером внешний reverse proxy с TLS (Caddy, Traefik или Nginx + Let's Encrypt), который проксирует `https://quiz.example.com` на `127.0.0.1:${HTTP_PORT}` с заголовками `Host`, `X-Forwarded-Proto` и поддержкой WebSocket Upgrade (`Upgrade`/`Connection`). Фронтенд использует относительные `/api` и `ws(s)://<host>/ws/...`, поэтому на HTTPS-странице автоматически выбирается `wss://` — код менять не нужно.
5. Убедитесь, что `client_max_body_size` внешнего прокси не меньше 60 МБ (импорт `.siq`; встроенный Nginx уже настроен на `60m`), а таймауты WebSocket достаточные (встроенный Nginx держит `/ws/` до 3600 с).
6. Резервные копии БД и медиа:

   ```bash
   python scripts/backup.py                 # копия в backups/partyquiz-YYYYMMDD-HHMMSS/
   python scripts/backup.py --keep 14       # хранить 14 последних копий
   ```

   Подробности — в `docs/DEPLOYMENT.md`.

## Маршруты и порты

| Что | Адрес / порт |
|---|---|
| Главная страница | `/` |
| ТВ-экран комнаты | `/screen/:roomCode` |
| Пульт ведущего | `/host/:roomCode` |
| Экран игрока | `/play/:roomCode` |
| Веб-анкета (без Telegram) | `/survey/:roomCode` (API: `GET/POST /api/rooms/{code}/survey`) |
| Результаты | `/results/:roomCode` |
| Админка: конструктор раундов | `/admin/builder` (`/admin` перенаправляет сюда) |
| Админка: банк вопросов | `/admin/bank` |
| Backend API (dev) | `http://127.0.0.1:8000`, Swagger: `/docs`, health: `/health` |
| Backend в Docker | `backend:8000` внутри сети Compose (наружу не проброшен) |
| WebSocket | `/ws/:roomCode` (dev — через Vite-прокси или напрямую на backend; в Docker — через Nginx, `ws://`/`wss://` по схеме страницы) |
| Frontend dev-сервер | `http://localhost:5173` |
| Docker frontend/Nginx | `http://localhost:${HTTP_PORT:-80}` |

В Docker Nginx проксирует `/api/` и `/media/` на `http://backend:8000`, `/ws/` — на WebSocket backend с Upgrade, остальные пути отдаёт `index.html` SPA. Фронтенд использует относительные пути `/api` и `ws(s)://<host>/ws/...`, поэтому не привязан к `localhost`.

## Структура проекта

```text
partyquiz/
├─ backend/
│  ├─ app/
│  │  ├─ main.py, config.py, models.py, schemas.py, database.py, deps.py, runtime.py, utils.py
│  │  ├─ seed_data.py, ws_manager.py, game_engine.py
│  │  ├─ routers/            # rooms.py, bank.py, bot.py, ws.py
│  │  └─ services/           # llm_client.py, ai_pack_generator.py, question_generator.py,
│  │                         # siq_importer.py, pack_importers.py, music_search.py
│  ├─ tests/                 # pytest: API, движок, импортеры, LLM-клиент, v1.1 (веб-анкета, «Ва-банк», номинации)
│  ├─ Dockerfile, requirements.txt
├─ frontend/
│  ├─ src/
│  │  ├─ pages/              # HomePage, ScreenPage, HostPage, PlayerPage, SurveyPage, ResultsPage, AdminPage
│  │  ├─ components/ui/      # GlassCard, QrCard, AnswerButton, BuzzButton, TimerBar,
│  │  │                      # Leaderboard, Podium, AwardsList, Badge, MediaPlayer
│  │  ├─ hooks/useGameSocket.ts, lib/, api.ts, App.tsx, main.tsx, types.ts
│  ├─ nginx.conf, vite.config.ts, Dockerfile, package.json
├─ bot/
│  ├─ main.py, config.py, api_client.py, questions_bank.py, handlers/, Dockerfile, requirements.txt
├─ data/
│  ├─ survey_questions.json  # 14 личных вопросов анкеты
│  ├─ general_questions.json # 30 стартовых вопросов
│  └─ media/                 # загруженные медиа (в .gitignore, кроме .gitkeep)
├─ docs/                     # GAME_ENGINE, GAME_RULES, WEBSOCKET_PROTOCOL, SECURITY, TESTING,
│                            # DEPLOYMENT, preview.png, screenshots/
├─ scripts/backup.py         # резервное копирование БД и медиа
├─ scripts/windows_start_helpers.ps1 # хелпер start.bat: IP, порт, секрет, мастер .env
├─ start.bat                 # быстрый запуск PartyQuiz на Windows по Wi‑Fi
├─ .agents/skills/           # проектные скиллы AI-агента (дизайн-система, QA Playwright)
├─ docker-compose.yml
├─ .env.example
├─ LICENSE
└─ README.md
```

## Тесты и сборка

```bash
# Backend-тесты (из backend/; используется venv с зависимостями из requirements.txt;
# tests/test_v1_1_features.py покрывает веб-анкету, номинации и «Ва-банк»)
cd backend && pytest -q

# Проверка типов и production-сборка фронтенда (из frontend/)
cd frontend && npm run build

# Проверка конфигурации Docker Compose (нужен .env)
docker compose config
```

## Документация

- `docs/GAME_ENGINE.md` — устройство игрового движка и жизненный цикл комнаты.
- `docs/GAME_RULES.md` — правила, механики, таймеры, очки и личный раунд.
- `docs/WEBSOCKET_PROTOCOL.md` — события WebSocket для экрана, ведущего и игроков.
- `docs/SECURITY.md` — роли, приватность анкет, защита загрузок и секретов.
- `docs/TESTING.md` — тесты и e2e-сценарии.
- `docs/DEPLOYMENT.md` — запуск, Docker Compose, HTTPS/WSS, резервное копирование.
- `PLAN.md` — план разработки, `PROGRESS.md` — журнал сессий.

## Лицензия

Проект распространяется под лицензией [MIT](LICENSE). © 2026 PartyQuiz contributors.
