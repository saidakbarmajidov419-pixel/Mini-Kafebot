# Переменные окружения

Настоящие пароли, токены и строки подключения сюда не записываются.

## Локальная разработка

Файл `.env` рядом с `server.py`. Образец: `.env.example`.

| Переменная | Сервис | Обязательная | Для чего нужна | Где получить |
|---|---|---|---|---|
| APP_ENV | локальный backend | нет | `development` оставляет SQLite и локальные фото | задаёте сами |
| PORT | локальный backend | нет | порт, по умолчанию 3000 | задаёте сами |
| ADMIN_LOGIN | локальный backend | да, при первом запуске | логин первого админа | задаёте сами |
| ADMIN_PASSWORD | локальный backend | да, при первом запуске | пароль первого админа | задаёте сами |
| BOT_TOKEN | локальный backend | нет | Telegram-бот | BotFather |
| WEBAPP_URL | локальный backend | нет | HTTPS-адрес Mini App | туннель или Vercel |
| DATABASE_URL | локальный backend | нет | если пусто, используется SQLite | не нужна локально |
| CAFE_DB | тесты | нет | путь к временной SQLite | задаёт тест |
| MEDIA_STORAGE | локальный backend | нет | `local` | задаёте сами |
| FRONTEND_URL | локальный backend | нет | адрес сайта | локальный адрес |
| BACKEND_URL | локальный backend | нет | адрес API | локальный адрес |
| CORS_ALLOWED_ORIGINS | локальный backend | нет | список сайтов через запятую | локальный адрес |

## Vercel

| Переменная | Сервис | Обязательная | Для чего нужна | Где получить |
|---|---|---|---|---|
| API_URL | Vercel | да | публичный HTTPS-адрес Railway, его сборка записывает в `public/config.js` | Railway, Settings, Networking, Public Domain |

`CLOUDINARY_API_SECRET` в Vercel не добавляйте.

## Railway

| Переменная | Сервис | Обязательная | Для чего нужна | Где получить |
|---|---|---|---|---|
| APP_ENV | Railway | да | `production` | задаёте сами |
| DATABASE_URL | Railway | да | подключение к Neon | Neon, Connection string |
| ADMIN_LOGIN | Railway | да, если база пустая | первый админ | задаёте сами |
| ADMIN_PASSWORD | Railway | да, если база пустая | пароль первого админа, не оставляйте `admin123` | задаёте сами |
| PORT | Railway | нет | Railway передаёт сам | Railway |
| FRONTEND_URL | Railway | да | адрес сайта на Vercel | Vercel, Domains |
| BACKEND_URL | Railway | да | публичный адрес Railway | Railway |
| CORS_ALLOWED_ORIGINS | Railway | да | адрес Vercel, без `*` | Vercel |
| WEBAPP_URL | Railway | да, если нужен бот | тот же адрес Vercel, обязательно `https://` | Vercel |
| BOT_TOKEN | Railway | нет | Telegram-бот | BotFather |
| MEDIA_STORAGE | Railway | да | `cloudinary` | задаёте сами |
| CLOUDINARY_CLOUD_NAME | Railway | да | имя облака | Cloudinary Dashboard |
| CLOUDINARY_API_KEY | Railway | да | ключ API | Cloudinary Dashboard |
| CLOUDINARY_API_SECRET | Railway | да | секрет API, только backend | Cloudinary Dashboard |
| CLOUDINARY_URL | Railway | нет | можно вместо трёх переменных выше | Cloudinary |

Достаточно либо `CLOUDINARY_URL`, либо трёх отдельных переменных.

## Neon

| Переменная | Сервис | Обязательная | Для чего нужна | Где получить |
|---|---|---|---|---|
| DATABASE_URL | Railway | да | строка PostgreSQL | Neon, Connect |

Для работы приложения берите pooled connection, в адресе обычно есть `-pooler`. Для ручного переноса данных можно взять direct connection. В строке должен быть SSL, обычно `sslmode=require`.

## Необязательные внешние сервисы

Cloudinary нужен в production, потому что диск Railway не хранит файлы постоянно. Платный тариф Cloudinary, Neon, Railway или Vercel может понадобиться, если закончится бесплатный лимит. Актуальные цены смотрите на сайтах сервисов.
