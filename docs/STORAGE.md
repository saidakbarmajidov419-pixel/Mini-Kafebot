# Neon Object Storage

Фото блюд в production хранятся в Neon Object Storage. Это S3-совместимое хранилище внутри проекта Neon.

Официальные страницы:

- https://neon.com/docs/storage/overview
- https://neon.com/docs/storage/get-started
- https://neon.com/docs/storage/buckets
- https://neon.com/docs/storage/objects
- https://neon.com/docs/storage/authentication
- https://neon.com/docs/storage/s3-compatibility
- https://neon.com/docs/storage/troubleshooting

Не копируйте в этот файл настоящие ключи и endpoint.

## Что хранится

В проекте есть только фото блюд. Аватаров, баннеров и личных документов нет. Поэтому ключи объектов такие:

```text
products/{номер_блюда}/{случайный_код}.webp
products/{номер_блюда}/{случайный_код}-thumb.webp
```

В PostgreSQL сохраняются:

- `dishes.photo` — путь показа картинки;
- `dishes.photo_public_id` — object key.

Само изображение в базу не кладётся. Истекающая подписанная ссылка основным идентификатором не является.

Статические файлы `logo.jpg`, `hero.jpg`, `calm.jpg`, `soup.jpg` и `tea.jpg` остаются в `public/img/` и публикуются вместе с frontend.

## Текущий bucket проекта

В проекте `ancient-cloud-29973554` на ветке production уже есть bucket `uploads` с уровнем **private**. Новый bucket не создавался. Уровень доступа через S3 ACL изменить нельзя.

Поэтому production должен использовать:

```env
AWS_S3_BUCKET_NAME=uploads
MEDIA_BUCKET_ACCESS=private
```

## Как показывать фото из private bucket

Вариант A. Оставить `uploads` private и отдавать фото блюд через backend `/api/media/...`. Backend проверяет, что ключ записан у блюда, читает объект своими ключами и возвращает файл. Подписанную ссылку можно выпустить отдельно, но в базу она не сохраняется.

Вариант B. Создать отдельный `public_read` bucket только для публичных фото блюд. Тогда браузер сможет открывать постоянный HTTPS-адрес. Приватные документы в этот bucket класть нельзя. Neon не даёт встроенный CDN, поэтому для большого меню позже можно поставить CDN перед public bucket.

Сейчас выбран вариант A: существующий bucket уже private, новый bucket без разрешения не создаётся, а фото меню не смешиваются с другими файлами.

Для текущего private bucket браузер открывает фото так:

```text
{адрес_Railway}/api/media/products/{id}/{код}.webp
```

## Где взять credentials и endpoint

В Neon Console нажмите **Connect** вверху боковой панели и откройте вкладку **Storage**.

Там можно выбрать клиент и скопировать параметры. Нужны:

```env
AWS_ACCESS_KEY_ID=
AWS_SECRET_ACCESS_KEY=
AWS_ENDPOINT_URL_S3=
AWS_REGION=
```

`AWS_ACCESS_KEY_ID` — это `token_id`.
`AWS_SECRET_ACCESS_KEY` — это `s3_secret_access_key`.

Отдельный credential можно создать в **Settings > Credentials**: **Create credential**, имя, scopes `storage:read` и `storage:write`. Backend и загружает, и удаляет файлы, поэтому нужны оба scope.

Точное значение endpoint берите только из Console или ответа Neon. Не подставляйте пример как рабочий адрес.

Все эти переменные добавляются только в Railway. В Vercel, frontend и GitHub их быть не должно.

Клиент backend использует boto3, `endpoint_url`, `signature_version="s3v4"` и `addressing_style="path"`.

## Проверка подключения

```bash
py -3 scripts/check_storage.py
```

Скрипт показывает наличие переменных, UTC-время, bucket, регион и результат подключения. Секреты и подписанные ссылки не печатает.

Если снова появится `RequestTimeTooSkewed`, сначала сверьте часы Windows с эталонным временем. Системное время без вашего разрешения не меняется.

Реальная запись тестового объекта в bucket запускается только после подтверждения:

```bash
set CONFIRM_STORAGE_TEST=yes
py -3 scripts/test_storage_roundtrip.py
```

Удаление тестового объекта тоже требует отдельного разрешения `CONFIRM_STORAGE_CLEANUP=yes`.

## Как проверить загрузку блюда

1. Убедитесь, что Railway задеплоил backend с новыми переменными.
2. Откройте сайт на Vercel и войдите админом.
3. Создайте или откройте блюдо и загрузите JPG, PNG или WEBP.
4. Backend проверит настоящие байты файла, уменьшит фото, переведёт его в WebP и загрузит объект.
5. В Neon откройте bucket и найдите ключ `products/...`.
6. В базе у блюда в `dishes.photo` должен быть путь `/api/media/products/...`, в `dishes.photo_public_id` — object key.

## Лимиты

По документации Neon:

- одна обычная загрузка — до 5 GiB;
- Free plan — 5 GB object storage на проект;
- хранилище работает в регионе проекта и без встроенного CDN.

В приложении лимит одной фотографии задаётся `PHOTO_MAX_BYTES`, по умолчанию 5 МБ. Pillow дополнительно ограничивает слишком большие изображения.

## Локальная разработка

По умолчанию `MEDIA_STORAGE=local`. Фото пишутся в `public/img/dishes/` или в `MEDIA_DIR` у тестов. Локальный запуск не ходит в production bucket, пока вы сами не зададите `MEDIA_STORAGE=neon` и ключи.

## Перенос старых фото

Сейчас в локальной базе нет загруженных файлов `/img/dishes/`. Если они появятся, перенос делается отдельно:

```bash
set CONFIRM_PHOTO_MOVE=yes
py -3 scripts/migrate_photos_to_neon.py
```

Скрипт не запускается при деплое, пишет журнал в `data/photo-migrate.log`, пропускает уже перенесённые записи и не удаляет оригиналы.
