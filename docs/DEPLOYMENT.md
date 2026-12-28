# Публикация

Облачный деплой из этой подготовки не выполнялся. Ниже шаги для новичка. Действия с подтверждением не запускайте заранее.

Локальная база `data/cafe.db` не удаляется. Миграции production, перенос данных и запись в production bucket выполняются только после вашего решения.

## Этап 1. GitHub

Репозиторий уже есть: `https://github.com/saidakbarmajidov419-pixel/Mini-Kafebot.git`.

1. Откройте github.com и войдите.
2. Если репозиторий ещё не создан, нажмите New repository и сделайте его приватным.
3. В папке проекта проверьте `.gitignore`. В Git не должны попасть `.env`, `data/`, `маълумот.txt`, `node_modules/` и `.neon`.
4. Посмотрите список файлов:

```bash
git status
git ls-files
```

5. Первый commit и `git push` делайте только после отдельного подтверждения.
6. Если секрет уже попал в коммит, одного `.gitignore` мало: ключ нужно заменить.

Ветка для Vercel и Railway: `main`.

Не выполняйте `git push`, смену приватности, `git reset --hard` и force push без отдельного решения.

## Этап 2. Neon

Проект Neon уже существует: `ancient-cloud-29973554` в организации `org-noisy-boat-66452978`. Новый проект создавать не нужно.

1. Откройте https://console.neon.tech/app/projects/ancient-cloud-29973554
2. Откройте **Connect** и скопируйте connection string.
3. Для Railway выберите pooled connection.
4. Для ручных миграций можно взять direct connection.
5. Проверьте, что в строке есть SSL.
6. Никому не отправляйте строку и не кладите её в GitHub.
7. Таблицы смотрите в разделе **Tables**.
8. Bucket смотрите в **Object storage**.
9. S3 credentials берите во вкладке **Storage** окна Connect.

Сначала безопасная проверка схемы:

```bash
py -3 scripts/migrate.py --check
```

Для предварительной проверки лучше отдельная тестовая ветка Neon. Её создание тоже требует подтверждения. Production-миграции не применяйте, пока не скажете отдельно.

Команда применения, только после подтверждения:

```bash
set CONFIRM_MIGRATE=yes
set CONFIRM_PRODUCTION_MIGRATE=yes
py -3 scripts/migrate.py --apply
```

Если в локальной базе уже есть сотрудники, блюда и заказы, сначала dry-run:

```bash
py -3 scripts/migrate_sqlite_to_postgres.py --dry-run
```

Настоящий перенос:

```bash
set CONFIRM_DATA_MOVE=yes
set CONFIRM_PRODUCTION_DATA_MOVE=yes
py -3 scripts/migrate_sqlite_to_postgres.py --apply
```

Хэши паролей админов и токены сессий копируются только при `CONFIRM_SECRETS_MOVE=yes`. Иначе после переноса первого админа создаст сам сервер из `ADMIN_LOGIN` и `ADMIN_PASSWORD`.

## Этап 3. Railway

1. Откройте railway.app и создайте проект.
2. Выберите Deploy from GitHub repo и укажите этот репозиторий.
3. Root Directory оставьте корнем репозитория.
4. Сборка идёт по `Dockerfile`.
5. Start Command: `python server.py`.
6. Healthcheck Path: `/health`.
7. Добавьте переменные из `docs/ENVIRONMENT.md` для Railway.
8. Для первой пустой базы задайте свой `ADMIN_PASSWORD`.
9. Схему PostgreSQL примените отдельно, не надейтесь, что сервер создаст её сам.
10. Дождитесь деплоя и откройте `https://ваш-домен.up.railway.app/health`.
11. Ожидаемый ответ: `{"status":"ok"}`.
12. Логи смотрите во вкладке Deployments / Logs.

`GET /health` лёгкий и не требует входа. Проверка базы доступна отдельно: `GET /ready`. Посетителю она не показывает внутренности, только `{"status":"ok"}` или ошибку недоступности.

Откат: в Railway откройте Deployments и верните предыдущий успешный деплой.

## Этап 4. Vercel

1. Откройте vercel.com и импортируйте тот же GitHub-репозиторий.
2. Framework Preset: Other.
3. Root Directory: корень репозитория, не `public`. Так сборка сможет записать `public/config.js`.
4. Install Command: можно оставить пустым.
5. Build Command: `node scripts/vercel-build.js`.
6. Output Directory: `public`.
7. Добавьте переменную `API_URL` со значением `https://ваш-домен.up.railway.app`.
8. Нажмите Deploy.

Отдельной тяжёлой frontend-сборки нет. `API_URL` — публичный адрес API. Это не секрет. Ключи Neon в Vercel не нужны.

После деплоя откройте сайт, проверьте меню и фото. Если API не отвечает, проверьте `API_URL` и CORS на Railway.

## Подключение Neon Object Storage

Полные шаги: `docs/STORAGE.md`.

1. В проекте уже есть private bucket `uploads`. Новый bucket создавать не нужно.
2. Нажмите **Connect**, откройте вкладку **Storage** и скопируйте credentials.
3. В Railway добавьте `MEDIA_STORAGE=neon`, `MEDIA_BUCKET_ACCESS=private` и переменные `AWS_*`.
4. Сделайте повторный деплой backend.
5. На сайте войдите админом и загрузите фото блюда.
6. В bucket должен появиться объект `products/...`.
7. В базе у блюда в `dishes.photo` должен быть путь `/api/media/products/...`.

`AWS_SECRET_ACCESS_KEY` нельзя добавлять в Vercel, во frontend и в GitHub.

## Этап 5. Соединение сервисов

1. В Railway укажите `FRONTEND_URL` и `CORS_ALLOWED_ORIGINS` равными адресу Vercel.
2. В Vercel укажите `API_URL` равным адресу Railway.
3. В Railway укажите `WEBAPP_URL` равным адресу Vercel, если пользуетесь ботом.
4. Перезапустите оба сервиса после смены переменных.
5. Проверьте вход админа и сотрудника.
6. Проверьте, что меню открывается и заказ проходит свой обычный путь.

## Этап 6. Проверка

1. Откройте сайт Vercel.
2. Обновите страницу.
3. Войдите админом и смените пароль, если он ещё простой.
4. Создайте сотрудника, блюдо и стол.
5. Загрузите фото блюда и проверьте, что оно видно у пешхизмата.
6. Проверьте логи Railway, если запрос не проходит.
7. Откройте `/health`.

## Этап 7. Обновление проекта

После правок, и только после подтверждения:

```bash
git add .
git status
git commit -m "Describe the change"
git push
```

Vercel и Railway сами соберут новую версию из ветки `main`.

## Локальный запуск после подготовки

```bash
py -3 server.py
py -3 scripts/migrate.py --check
py -3 tests/flow.py
py -3 tests/deploy.py
py -3 tests/storage.py
```

Отдельной frontend-сборки для локальной работы нет. Файл `public/config.js` остаётся с пустым адресом, и сайт ходит на тот же сервер.

## Порядок безопасного деплоя

1. Исправить локальные ошибки.
2. Проверить локальное приложение.
3. Проверить Neon PostgreSQL.
4. Проверить Neon Object Storage.
5. Подготовить миграции.
6. Сделать резервную копию `data/cafe.db`.
7. Проверить схему на тестовой ветке.
8. Получить разрешение на production-миграции.
9. Проверить готовность backend.
10. Подготовить GitHub.
11. Получить разрешение на git push.
12. Развернуть backend на Railway.
13. Проверить `/health`.
14. Подключить frontend на Vercel.
15. Проверить запросы к API.
16. Проверить фотографии.
17. Проверить вход администратора.
18. Проверить основные операции кафе.
19. Провести финальный smoke test.

## Стоимость и ограничения

Нужны GitHub, Vercel, Railway и Neon. Object Storage входит в проект Neon. Telegram-бот нужен только если Mini App должен открываться из Telegram.

Бесплатные или пробные лимиты у этих сервисов меняются. Следите за лимитами запросов, базы, трафика и хранения фото.

Диск Railway не подходит для постоянных фото. Поэтому production использует Neon Object Storage.

Делайте копию данных: экспорт Neon и сохранение важных фото. Локальный файл `data/cafe.db` храните отдельно, пока облако не проверено.
