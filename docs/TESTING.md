# Проверки

Секреты и строки подключения в этот файл не записываются.

## Команды

```bash
py -3 -m py_compile server.py db.py store.py media.py tg.py i18n.py
py -3 tests/flow.py
py -3 tests/deploy.py
py -3 tests/storage.py
py -3 scripts/check_neon.py
py -3 scripts/check_storage.py
py -3 scripts/migrate.py --check
py -3 scripts/migrate_sqlite_to_postgres.py --dry-run
py -3 scripts/test_storage_roundtrip.py
```

`scripts/test_storage_roundtrip.py` без `CONFIRM_STORAGE_TEST=yes` ничего не загружает.

## Что проверять перед публикацией

| Проверка | Ожидание |
|---|---|
| Синтаксис Python | файлы компилируются |
| Локальный сценарий кафе | `tests/flow.py` печатает OK |
| Health, CORS, фото | `tests/deploy.py` печатает OK |
| Подготовка изображения | `tests/storage.py` печатает OK |
| PostgreSQL | `SELECT 1` возвращает 1 |
| Миграции | `--check` показывает таблицы и ничего не создаёт |
| SQLite | dry-run не меняет `data/cafe.db` |
| Storage | `check_storage.py` подключается без печати ключей |
| Frontend | в `public/` нет секретов и нет жёсткого localhost API |
| Git | `.env` и `data/cafe.db` не отслеживаются |

## Результат текущей подготовки

| Проверка | Статус | Комментарий |
|---|---|---|
| Синтаксис Python | PASS | файлы компилируются |
| `tests/flow.py` | PASS | OK |
| `tests/deploy.py` | PASS | health, CORS, фото |
| `tests/storage.py` | PASS | WebP и mock upload |
| PostgreSQL `SELECT 1` | PASS | база `neondb`, версия 18.7 |
| Таблицы Neon | PASS | таблиц пока нет |
| `scripts/migrate.py --check` | PASS | `001_initial` pending, изменений нет |
| Dry-run SQLite | PASS | 316 строк, файл открыт только для чтения |
| Storage connect | PASS | bucket `uploads`, объектов 0 |
| Тестовая загрузка в bucket | NOT RUN | нет подтверждения на запись |
| Production-миграции | NOT RUN | нужно подтверждение |
| Перенос данных | NOT RUN | нужно подтверждение |
| Vercel и Railway | NOT RUN | деплой не выполнялся |

Production-миграции, перенос данных, запись в bucket, commit, push и деплой в этот список успешных проверок не входят, пока нет отдельного подтверждения.
