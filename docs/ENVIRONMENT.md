# Переменные окружения

Настоящие пароли, токены и строки подключения сюда не записываются.

Backend лежит в корне репозитория. Образец: `.env.example`.
Frontend не использует Vite. Для Vercel нужен только публичный `API_URL`. Образец: `frontend.env.example`.

Приложение читает только переменные из таблиц ниже. `DEBUG` в коде не используется: ошибки посетителю всегда отдаются без traceback. `BACKEND_URL` тоже не читается кодом; адрес API для сайта задаёт `API_URL` на Vercel.

## Локальная разработка

| Переменная | Сервис | Обязательная | Для чего нужна | Где получить |
|---|---|---|---|---|
| APP_ENV | локальный backend | нет | `development` оставляет SQLite и локальные фото | задаёте сами |
| PORT | локальный backend | нет | порт, по умолчанию 3000 | задаёте сами |
| ADMIN_LOGIN | локальный backend | да, при первом запуске | логин первого админа | задаёте сами |
| ADMIN_PASSWORD | локальный backend | да, при первом запуске | пароль первого админа | задаёте сами |
| BOT_TOKEN | локальный backend | нет | Telegram-бот в том же процессе | BotFather |
| RUN_BOT | локальный backend | нет | `1` запускает бота, `0` выключает | задаёте сами |
| WEBAPP_URL | локальный backend | нет | HTTPS-адрес Mini App | туннель или Vercel |
| DATABASE_URL | локальный backend | нет | `neon env pull` записывает её в `.env`, но локальный запуск остаётся на SQLite, пока нет `APP_ENV=production` или `CAFE_USE_NEON=1` | Neon, Connect |
| CAFE_USE_NEON | локальный backend | нет | `1` разрешает локально открыть Neon; для обычной разработки не включайте | задаёте сами |
| CAFE_DB | тесты | нет | путь к временной SQLite | задаёт тест |
| MEDIA_STORAGE | локальный backend | нет | `local` | задаёте сами |
| PHOTO_MAX_BYTES | backend | нет | лимит фото, по умолчанию 5 МБ | задаёте сами |
| PHOTO_MAX_SIDE | backend | нет | большая сторона после сжатия | задаёте сами |
| PHOTO_WEBP_QUALITY | backend | нет | качество WebP | задаёте сами |
| FRONTEND_URL | локальный backend | нет | адрес сайта для CORS | локальный адрес |
| CORS_ALLOWED_ORIGINS | локальный backend | нет | список сайтов через запятую | локальный адрес |

## Vercel

| Переменная | Сервис | Обязательная | Для чего нужна | Где получить |
|---|---|---|---|---|
| API_URL | Vercel | да | публичный HTTPS-адрес Railway. Сборка `scripts/vercel-build.js` записывает его в `public/config.js` | Railway, Settings, Networking, Public Domain |

Обычный HTML не читает переменные Vercel сам. Поэтому выбран один способ: публичный `config.js` без секретов. Rewrite `/api` на Railway одновременно не включался.

Ключи Neon Object Storage в Vercel не добавляйте.

## Railway

| Переменная | Сервис | Обязательная | Для чего нужна | Где получить |
|---|---|---|---|---|
| APP_ENV | Railway | да | `production` | задаёте сами |
| DATABASE_URL | Railway | да | подключение к Neon PostgreSQL | Neon, Connect |
| ADMIN_LOGIN | Railway | да, если база пустая | первый админ | задаёте сами |
| ADMIN_PASSWORD | Railway | да, если база пустая | пароль первого админа | задаёте сами |
| PORT | Railway | нет | Railway передаёт сам | Railway |
| FRONTEND_URL | Railway | да | адрес сайта на Vercel | Vercel, Domains |
| CORS_ALLOWED_ORIGINS | Railway | да | адрес Vercel, без `*` | Vercel |
| WEBAPP_URL | Railway | да, если нужен бот | тот же адрес Vercel, обязательно `https://` | Vercel |
| BOT_TOKEN | Railway | нет | Telegram-бот | BotFather |
| RUN_BOT | Railway | нет | в образе уже `0`. Ставьте `1` только на одном экземпляре | задаёте сами |
| MEDIA_STORAGE | Railway | да | `neon` | задаёте сами |
| MEDIA_BUCKET_ACCESS | Railway | да | `private`, потому что существующий bucket `uploads` создан как private | должно совпадать с bucket |
| AWS_ACCESS_KEY_ID | Railway | да | S3 Access Key ID, это `token_id` | Neon, Connect, вкладка Storage |
| AWS_SECRET_ACCESS_KEY | Railway | да | секрет storage, только backend | Neon, Connect, вкладка Storage |
| AWS_ENDPOINT_URL_S3 | Railway | да | endpoint ветки | Neon, Connect, вкладка Storage |
| AWS_REGION | Railway | да | регион storage проекта, сейчас `eu-central-1` | Neon, Connect, вкладка Storage |
| AWS_S3_BUCKET_NAME | Railway | да | `uploads` | Neon, Object storage |

`BOT_TOKEN` относится к Telegram-боту этого же кафе. Бот не отдельный репозиторий: код лежит в `tg.py` и `server.py`. Если токен задан и `RUN_BOT=1`, сервер сам начинает long poll. Два процесса с одним токеном дают ошибку Telegram 409.

## Neon

| Переменная | Сервис | Обязательная | Для чего нужна | Где получить |
|---|---|---|---|---|
| DATABASE_URL | Railway | да | строка PostgreSQL | Neon, Connect |
| AWS_* | Railway | да | Object Storage | Neon, Connect, вкладка Storage |

Для работы приложения берите pooled connection, в адресе обычно есть `-pooler`. Для ручных миграций и переноса данных можно взять direct connection `DATABASE_URL_UNPOOLED`. В строке должен быть SSL, обычно `sslmode=require`.

Подробности bucket и ключей: `docs/STORAGE.md`.

## Необязательные внешние сервисы

Отдельный CDN для фото не обязателен. Neon Object Storage отдаёт файлы из региона проекта. Платные лимиты Neon, Railway и Vercel могут понадобиться позже. Актуальные цены смотрите на сайтах сервисов.
