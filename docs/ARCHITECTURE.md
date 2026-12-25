# Архитектура

## Стек

- Язык: Python 3.13, стандартная библиотека плюс `psycopg` и `cloudinary` для облака.
- Frontend: HTML, CSS и JavaScript в папке `public/`. Отдельного React или Node-приложения нет.
- Backend: один процесс `server.py` на `http.server`.
- Локальная база: SQLite, файл `data/cafe.db`.
- Облачная база: PostgreSQL на Neon через `DATABASE_URL`.
- Фото блюд в разработке: файлы `public/img/dishes/`.
- Фото блюд в production: Cloudinary.
- Бот: Telegram long poll в том же процессе, если задан `BOT_TOKEN`.

Стек не менялся. Django, React и отдельный Node-сервер не добавлялись.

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
├── Neon
│   └── PostgreSQL
└── Cloudinary
    └── Фото блюд
```

Пользователь открывает сайт на Vercel. Сайт отправляет HTTPS-запросы на Railway. Railway читает и пишет Neon. Загруженное фото блюда Railway отправляет в Cloudinary и сохраняет HTTPS-ссылку в Neon.

Frontend не подключается к Neon и не знает `CLOUDINARY_API_SECRET`.

## Папки

- `public/` — интерфейс, стили, скрипт, статические картинки.
- `server.py` — HTTP, CORS, `/health`, раздача статики для локального запуска.
- `db.py` — правила кафе и SQL.
- `store.py` — выбор SQLite или PostgreSQL.
- `media.py` — локальные файлы или Cloudinary.
- `data/cafe.db` — локальные данные. В Git не попадает.
- `docs/` — инструкции.
- `scripts/` — сборка адреса API для Vercel и ручной перенос данных.

## Поток данных

1. Сотрудник открывает Mini App.
2. Frontend берёт адрес API из `window.CAFE_API`. Пустая строка значит тот же сервер, что и сайт.
3. После входа frontend хранит токен и передаёт его в заголовке `Authorization: Bearer`.
4. Backend проверяет токен и роль.
5. Данные пишутся в SQLite локально или в Neon в production.

Авторизация построена на токене, не на cookie. Поэтому для разных доменов Vercel и Railway достаточно CORS и заголовка `Authorization`.

## Роли

- Админ входит логином и паролем.
- Пешхизмат, ошпаз и касир выбирают имя.
- Ключи ролей в базе остаются `waiter`, `cook`, `cashier`.

## Изображения

Статические файлы едут вместе с frontend:

- `public/img/logo.jpg`
- `public/img/hero.jpg`
- `public/img/calm.jpg`
- `public/img/soup.jpg`
- `public/img/tea.jpg`

Динамические изображения — только фото блюд, которые админ загружает в меню. Аватаров, баннеров из кабинета и фото пользователей в проекте нет.

Путь загрузки:

```text
Админ выбирает файл
→ браузер сжимает его в JPEG
→ POST/PATCH /api/admin/dishes
→ backend проверяет тип и настоящие байты файла
→ Cloudinary или локальная папка
→ в dishes.photo сохраняется ссылка
→ в dishes.photo_public_id сохраняется public_id Cloudinary
```

Папка Cloudinary: `kafe-saidakbar/dishes`. Имя файла случайное, без имени сотрудника.

## База

Схема создаётся при старте через `db.init()`. Отдельного Alembic нет. Повторный старт безопасен: таблицы создаются только если их ещё нет, недостающие колонки добавляются.

Локально данные не удаляются. Файл `data/cafe.db` скрипты переноса не стирают.
