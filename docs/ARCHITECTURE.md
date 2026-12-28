# Архитектура

## Стек

- Язык: Python 3.13, стандартная библиотека плюс `psycopg`, `boto3` и `Pillow`.
- Frontend: HTML, CSS и JavaScript в папке `public/`. Отдельного React или Node-приложения нет.
- Backend: один процесс `server.py` на `http.server`.
- Локальная база: SQLite, файл `data/cafe.db`.
- Облачная база: PostgreSQL на Neon через `DATABASE_URL`. Проект `ancient-cloud-29973554`, база `neondb`.
- Фото блюд в разработке: файлы `public/img/dishes/`.
- Фото блюд в production: Neon Object Storage, private bucket `uploads`.
- Бот: Telegram long poll. Локально он стартует вместе с сервером, если задан `BOT_TOKEN`. В production бот стартует только при `RUN_BOT=1`, чтобы несколько экземпляров Railway не спорили за один токен.

Стек приложения не менялся. Django, React и отдельный Node-сервер не добавлялись.

## Почему разделение безопасное

Интерфейс уже статический. Он открывается как Mini App и ходит в JSON API. Поэтому:

- Vercel отдаёт `public/`;
- Railway запускает `server.py`;
- браузер вызывает API по адресу из `public/config.js`.

Локально `py -3 server.py` по-прежнему отдаёт и сайт, и API с одного адреса `http://127.0.0.1:3000`.

## Схема публикации

```text
GitHub
├── Vercel
│   └── Frontend (public/)
├── Railway
│   └── Backend API (server.py)
└── Neon
    ├── PostgreSQL
    └── Object Storage
```

Пользователь открывает сайт на Vercel. Сайт отправляет HTTPS-запросы на Railway. Railway читает и пишет Neon PostgreSQL. Загруженное фото блюда Railway обрабатывает и кладёт в Neon Object Storage. В базе остаются путь показа и object key.

Frontend не подключается к Neon и не знает `AWS_SECRET_ACCESS_KEY`.

## Папки

- `public/` — интерфейс, стили, скрипт, статические картинки.
- `server.py` — HTTP, CORS, `/health`, раздача статики для локального запуска.
- `db.py` — правила кафе и SQL.
- `store.py` — выбор SQLite или PostgreSQL.
- `media.py` — локальные файлы или Neon Object Storage.
- `migrations/` — версионированная схема PostgreSQL.
- `data/cafe.db` — локальные данные. В Git не попадает.
- `docs/` — инструкции.
- `scripts/` — проверка Neon, миграции, перенос данных и сборка адреса API для Vercel.

## Поток данных

1. Сотрудник открывает Mini App.
2. Frontend берёт адрес API из `window.CAFE_API`. Пустая строка значит тот же сервер, что и сайт.
3. После входа frontend хранит токен и передаёт его в заголовке `Authorization: Bearer`.
4. Backend проверяет токен и роль.
5. Данные пишутся в SQLite локально или в Neon в production.

Авторизация построена на токене, не на cookie. Поэтому для разных доменов Vercel и Railway достаточно CORS и заголовка `Authorization`. CSRF для cookie здесь не нужен. Токен лежит в `localStorage` браузера сотрудника. Это удобно для Mini App, но для полноценной коммерческой эксплуатации слабее серверной cookie-сессии: украденный токен действует до истечения срока, нет серверного списка устройств и нет отдельной защиты от XSS.

## Роли

- Админ входит логином и паролем.
- Пешхизмат, ошпаз и касир выбирают имя.
- Ключи ролей в базе остаются `waiter`, `cook`, `cashier`.

Админские и рабочие запросы проверяются на сервере. Сотрудник не может вызвать чужой раздел только потому, что кнопка есть в интерфейсе.

## Изображения

Статические файлы едут вместе с frontend:

- `public/img/logo.jpg`
- `public/img/hero.jpg`
- `public/img/calm.jpg`
- `public/img/soup.jpg`
- `public/img/tea.jpg`

Динамические изображения — только фото блюд, которые админ загружает в меню.

Путь загрузки:

```text
Админ выбирает файл
→ браузер отправляет data URL
→ POST/PATCH /api/admin/dishes
→ backend проверяет настоящие байты файла
→ Pillow уменьшает фото, сохраняет пропорции и пишет WebP
→ Neon Object Storage или локальная папка
→ в dishes.photo сохраняется путь показа
→ в dishes.photo_public_id сохраняется object key
```

Ключ объекта: `products/{id}/{случайный_код}.webp`. Подписанная ссылка в базу не записывается.

Для private bucket выбран показ через `/api/media/...`. Backend отдаёт только ключ, который уже записан у блюда. Произвольный файл из bucket так открыть нельзя.

## База

Локальная SQLite по-прежнему создаётся при старте. PostgreSQL больше не создаётся неожиданно при импорте или старте сервера. Схему применяет `python scripts/migrate.py --apply` после проверки `--check`.

Локально данные не удаляются. Файл `data/cafe.db` скрипты переноса не стирают.
