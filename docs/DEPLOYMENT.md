# Публикация

Облачный деплой из этой подготовки не выполнялся. Ниже шаги, которые нужно сделать вручную.

Локальная база `data/cafe.db` не удаляется. Перенос данных в Neon и перенос старых фото в Cloudinary запускаются только отдельной командой и только после вашего решения.

## Этап 1. GitHub

1. Откройте github.com и войдите.
2. Нажмите New repository. Сделайте репозиторий приватным, если в истории не должно быть лишнего.
3. На компьютере в папке проекта проверьте, что `.env`, `data/` и `маълумот.txt` не попадут в коммит. Они уже указаны в `.gitignore`.
4. Если Git ещё не создан:

```bash
git init
git add .
git status
git commit -m "Prepare cafe Mini App for Vercel, Railway, Neon and Cloudinary"
git branch -M main
git remote add origin https://github.com/ВАШ_АККАУНТ/ВАШ_РЕПОЗИТОРИЙ.git
git push -u origin main
```

Не добавляйте `.env`. Если секрет уже попал в коммит, одного `.gitignore` мало: ключ нужно заменить.

Ветка для Vercel и Railway: `main`.

## Этап 2. Neon

1. Откройте console.neon.tech и создайте проект.
2. Создайте базу, например `cafe`.
3. Откройте Connect и скопируйте connection string.
4. Для Railway выберите pooled connection.
5. Проверьте, что в строке есть SSL.
6. Никому не отправляйте строку и не кладите её в GitHub.
7. Вставьте строку только в Railway как `DATABASE_URL`.

Приложение само создаст таблицы при старте. Старый файл SQLite при этом не трогается.

Если в локальной базе уже есть сотрудники, блюда и заказы, их нужно перенести отдельно. Скрипт:

```bash
set CONFIRM_DATA_MOVE=yes
set DATABASE_URL=строка_neon
py -3 scripts/migrate_sqlite_to_postgres.py
```

Не запускайте перенос, пока не решите сохранить облачную копию. Скрипт останавливается, если в PostgreSQL уже есть сотрудники.

## Этап 3. Railway

1. Откройте railway.app и создайте проект.
2. Выберите Deploy from GitHub repo и укажите этот репозиторий.
3. Root Directory оставьте корнем репозитория.
4. Сборка идёт по `Dockerfile`.
5. Start Command: `python server.py`.
6. Healthcheck Path: `/health`.
7. Добавьте переменные из `docs/ENVIRONMENT.md` для Railway.
8. Для первой пустой базы задайте свой `ADMIN_PASSWORD`.
9. Дождитесь деплоя и откройте `https://ваш-домен.up.railway.app/health`.
10. Ожидаемый ответ: `{"status": "ok"}`.

Миграции схемы выполняются при старте `server.py` через `db.init()`. Отдельная опасная команда не нужна. Держите один экземпляр сервиса. На PostgreSQL старт берёт advisory lock, чтобы два процесса не создавали схему одновременно.

Откат: в Railway откройте Deployments и верните предыдущий успешный деплой.

## Этап 4. Vercel

1. Откройте vercel.com и импортируйте тот же GitHub-репозиторий.
2. Framework Preset: Other.
3. Root Directory: корень репозитория, не `public`.
4. Install Command: можно оставить пустым.
5. Build Command: `node scripts/vercel-build.js`.
6. Output Directory: `public`.
7. Добавьте переменную `API_URL` со значением `https://ваш-домен.up.railway.app`.
8. Нажмите Deploy.

`API_URL` — публичный адрес API. Это не секрет. Секреты Cloudinary и Neon в Vercel не нужны.

## Подключение Cloudinary

1. Откройте cloudinary.com и зарегистрируйтесь.
2. Создайте или выберите cloud environment.
3. На Dashboard скопируйте Cloud Name.
4. Скопируйте API Key.
5. Скопируйте API Secret.
6. В Railway откройте Variables и добавьте:
   - `CLOUDINARY_CLOUD_NAME`
   - `CLOUDINARY_API_KEY`
   - `CLOUDINARY_API_SECRET`
   - `MEDIA_STORAGE=cloudinary`
7. Сделайте повторный деплой backend.
8. На сайте войдите админом и загрузите фото блюда.
9. В Neon проверьте, что у блюда в `dishes.photo` появилась ссылка `https://res.cloudinary.com/...`.
10. Обновите сайт на Vercel и убедитесь, что фото видно.

API Secret нельзя добавлять в Vercel, во frontend и в GitHub.

Если старые фото уже лежат в `public/img/dishes/`, перенос делается отдельно:

```bash
set CONFIRM_PHOTO_MOVE=yes
py -3 scripts/migrate_photos_to_cloudinary.py
```

Скрипт копирует файлы, пишет журнал в `data/photo-migrate.log`, пропускает уже перенесённые ссылки и не удаляет оригиналы.

## Этап 5. Соединение сервисов

1. В Railway укажите `FRONTEND_URL` и `CORS_ALLOWED_ORIGINS` равными адресу Vercel, например `https://cafe.vercel.app`.
2. В Railway укажите `BACKEND_URL` и в Vercel укажите `API_URL` равными адресу Railway.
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

После правок в Cursor:

```bash
git add .
git status
git commit -m "Describe the change"
git push
```

Vercel и Railway сами соберут новую версию из ветки `main`.

## Локальный запуск после подготовки

```bash
# backend и сайт вместе
py -3 server.py

# схема
# создаётся сама при старте

# тесты
py -3 tests/flow.py
py -3 tests/deploy.py
```

Отдельной frontend-сборки для локальной работы нет. Файл `public/config.js` остаётся с пустым адресом, и сайт ходит на тот же сервер.

## Стоимость и ограничения

Нужны GitHub, Vercel, Railway, Neon и Cloudinary. Telegram-бот нужен только если Mini App должен открываться из Telegram.

Бесплатные или пробные лимиты у этих сервисов меняются. Нельзя обещать, что всё всегда будет бесплатно. Следите за лимитами запросов, базы, трафика и хранения фото.

Диск Railway не подходит для постоянных фото. Поэтому production использует Cloudinary.

Делайте копию данных: экспорт Neon и сохранение важных фото. Локальный файл `data/cafe.db` храните отдельно, пока облако не проверено.
