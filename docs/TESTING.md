# Проверки

Облачные кабинеты Vercel, Railway, Neon и Cloudinary в этой подготовке не открывались.

## Что запускалось

| Проверка | Команда | Результат |
|---|---|---|
| Синтаксис Python | `py -3 -m py_compile server.py db.py store.py media.py tg.py i18n.py` | PASS |
| Старый сценарий кафе | `py -3 tests/flow.py` | PASS |
| Health, CORS, фото, секреты frontend | `py -3 tests/deploy.py` | PASS |
| Локальный `/health` | запрос к `http://127.0.0.1:3000/health` | PASS, `{"status": "ok"}` |
| Локальный экран входа и меню | браузер, `http://127.0.0.1:3000/` | PASS |
| Синтаксис frontend через Node | `node --check public/app.js` | NOT RUN, Node.js на этом компьютере не найден |
| Сборка Vercel | `node scripts/vercel-build.js` | NOT RUN, Node.js на этом компьютере не найден |
| Подключение Neon | реальный `DATABASE_URL` | NOT RUN |
| Загрузка в Cloudinary | реальные ключи Cloudinary | NOT RUN |
| Публикация Vercel и Railway | кабинеты сервисов | NOT RUN |

Тесты используют временную SQLite и не пишут фото в `public/img/dishes/`.

Локальная база `data/cafe.db` не очищалась. В ней 3 блюда, загруженных файлов `/img/dishes/` у них нет. Статические фото чая и супа на меню открылись.

## Что требует ваших аккаунтов

- публикация Vercel;
- публикация Railway;
- подключение Neon;
- загрузка фото в Cloudinary;
- вход в Mini App по публичному HTTPS-адресу.
