# TaskTracker — Етапи 2–7 (Python + Django)

REST API для керування користувачами, проєктами, задачами, коментарями та файлами. Реалізація: Python 3.11+, Django 5, Django REST Framework.

## Запуск у Windows / VS Code

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python manage.py makemigrations tracker
python manage.py migrate
python manage.py runserver
```

За замовчуванням використовується SQLite — PostgreSQL для локального запуску не потрібен. Django автоматично створює окрему тестову базу під час запуску тестів.

## OpenAPI / Swagger (Етап 3)

- Swagger UI: http://127.0.0.1:8000/api/docs/
- ReDoc: http://127.0.0.1:8000/api/redoc/
- OpenAPI JSON: http://127.0.0.1:8000/api/schema/

## Основні endpoint-и

| Метод | Endpoint | Опис |
|---|---|---|
| GET | `/api/health/` | Перевірка API |
| CRUD | `/api/users/` | Користувачі |
| CRUD | `/api/projects/` | Проєкти з вкладеними задачами |
| PUT/DELETE | `/api/projects/{id}/members/{user_id}/` | Додати/видалити учасника |
| CRUD | `/api/tasks/` | Задачі з коментарями |
| PATCH | `/api/tasks/{id}/status/` | Змінити статус задачі |
| GET/POST | `/api/projects/{id}/tasks/` | Задачі проєкту |
| GET/POST | `/api/tasks/{id}/comments/` | Коментарі задачі |
| CRUD | `/api/comments/` | Коментарі |
| CRUD | `/api/attachments/` | Метадані файлів |
| POST | `/api/files/upload/` | Завантажити файл (multipart/form-data) |
| GET | `/api/files/{id}/download/` | Завантажити файл клієнту |

## Фільтрація, пошук, сортування, пагінація

```http
GET /api/tasks/?page=2&status=Todo&priority=High&ordering=-created_at
GET /api/tasks/?search=підготувати
GET /api/comments/?task=1
```

DRF повертає колекції сторінками по 10 елементів. Фільтри доступні для полів, зазначених у ViewSet. `ordering=-created_at` сортує за спаданням.

## Завантаження файлів

Надішліть `multipart/form-data` на `/api/files/upload/` з полями:
- `task`: ID задачі;
- `file`: файл.

Дозволені типи: PNG, JPEG, PDF, TXT. Максимальний розмір — 5 МБ. У відповіді буде `download_url`. Файл можна отримати через GET за цим URL.

Приклад через curl:

```bash
curl -X POST http://127.0.0.1:8000/api/files/upload/ \
  -F "task=1" -F "file=@notes.txt"
```

## Інтеграційні тести (Етап 3)

```powershell
python manage.py test tracker
```

Django TestCase запускає тести в окремій ізольованій тестовій базі (test database), створює тестові fixtures через `setUp()` і очищує її після тестів. Тести перевіряють запит, HTTP-відповідь і зміни в БД: створення задачі/коментаря, вкладені задачі проєкту, RFC 7807-помилки, завантаження/скачування файлу та відхилення неправильного типу файлу.

## RFC 7807 Problem Details

Помилки API повертаються з `Content-Type: application/problem+json` та полями `type`, `title`, `status`, `detail`, `errors`. Наприклад, помилка валідації має HTTP 400.

## Оптимізація N+1

У `tracker/views.py` використані:
- `select_related()` для FK (owner, project, assignee, author);
- `prefetch_related()` для reverse/M2M зв’язків (tasks, comments, members, attachments).

## Структура

- `config/` — конфігурація Django та маршрути документації;
- `tracker/models.py` — моделі та зв’язки;
- `tracker/serializers.py` — серіалізація та валідація;
- `tracker/views.py` — CRUD, eager loading і файлові endpoint-и;
- `tracker/tests.py` — інтеграційні тести.

Для навчального проєкту доступ до API відкритий (`AllowAny`). У production потрібно додати автентифікацію, права доступу та налаштування безпечного сховища файлів.

---

# Етап 4. Фонові задачі, зовнішні інтеграції, оптимізація

## 0. Запуск (Windows / VS Code)

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.dev.example .env          # dev-конфігурація; .env не потрапляє в git
python manage.py makemigrations tracker  # створить міграції (нова модель BackgroundJob + індекс)
python manage.py migrate
python manage.py test tracker            # усі тести (етапи 3–4)
python manage.py runserver
```

Swagger: http://127.0.0.1:8000/api/docs/

## 1. Конфігурація через змінні оточення (12-factor)

- Усі налаштування читаються з оточення (`config/settings.py`); файл `.env` — лише зручність для dev, реальні змінні оточення мають пріоритет.
- Режим задається `DJANGO_ENV=dev|prod`. У **prod** застосунок не стартує без `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, (для PostgreSQL) `DB_PASSWORD`; `DEBUG=true` та приклад-ключі заборонені; увімкнено secure-cookies/HTTPS-редирект.
- Шаблони: `.env.dev.example`, `.env.prod.example` (без реальних секретів). `.env` додано до `.gitignore`.
- БД: `DB_ENGINE=sqlite` (за замовч.) або `postgres`.
- Запуск у prod-режимі: задайте змінні (див. `.env.prod.example`) і `DJANGO_ENV=prod`.

## 2. Фонове опрацювання без брокера

`POST /api/projects/{id}/report/` генерує CSV-звіт по задачах проєкту.

- `tracker/background.py` — `ThreadPoolExecutor` усередині застосунку (кількість потоків: `BACKGROUND_WORKERS`).
- Обробник створює запис `BackgroundJob` (стан у БД), ставить функцію в чергу **після коміту** і одразу повертає **`202 Accepted`** + `Location: /api/jobs/{id}/`.
- Стан: `GET /api/jobs/{id}/` → `queued → running → succeeded | failed`, `progress` 0–100.
- Результат: `GET /api/jobs/{id}/result/` (CSV; `409`, якщо ще не готовий).
- Помилки у фоні логуються й записуються в `job.error`; потік закриває свої з’єднання з БД.

Демонстрація (у `.env` dev стоїть `REPORT_STEP_DELAY_SECONDS=5` — штучна «довга» робота):

```powershell
curl.exe -i -X POST http://127.0.0.1:8000/api/projects/1/report/   # відповідь приходить миттєво (202)
curl.exe http://127.0.0.1:8000/api/jobs/1/                          # running, потім succeeded
curl.exe -o report.csv http://127.0.0.1:8000/api/jobs/1/result/
```

Обмеження: черга в пам’яті процесу — при перезапуску задачі, що не встигли виконатись, губляться (для масштабування на кілька процесів потрібен брокер, що виходить за межі етапу).

## 3. Зовнішній REST-сервіс + кеш

Використано публічний API свят [Nager.Date](https://date.nager.at) (без ключа).

| Endpoint | Опис |
|---|---|
| `GET /api/external/holidays/?country=UA&year=2026` | Список свят; заголовок `X-Cache: MISS / HIT / STALE` |
| `GET /api/tasks/{id}/due-date-check/?country=UA` | Чи дедлайн задачі припадає на свято/вихідний |

Стійкість (`tracker/external.py`):
- тайм-аут `(connect=3 c, read=5 c)` на кожен запит (`EXTERNAL_API_*` у `.env`);
- до 2 повторів з експоненційною паузою для тайм-аутів, мережевих помилок, 429/5xx; 4xx не повторюються;
- мережеві збої → `504` (тайм-аут) / `503` (недоступний) / `502` (некоректна відповідь) у форматі RFC 7807;
- кеш результату на `EXTERNAL_CACHE_TTL` с (Django cache, LocMem); якщо сервіс упав — віддається «застаріла копія» (`STALE`), якщо її нема — помилка 503/504;
- `due-date-check` деградує граційно: при збої сервісу повертає `200` з `holiday_check: "unavailable"`.

Перевірка вручну: викличте endpoint двічі — другий раз `X-Cache: HIT`. Для імітації збою задайте `EXTERNAL_API_BASE_URL=http://127.0.0.1:9` і перезапустіть сервер — отримаєте `503`.

## 4. Оптимізація запитів до БД

**Вузьке місце:** `GET /api/tasks/?status=Todo&priority=High&ordering=-created_at` — фільтр за `status`+`priority` і сортування за `created_at`. Без індексу БД робить повне сканування таблиці та окреме сортування (`SCAN` + `USE TEMP B-TREE FOR ORDER BY`).

**Рішення:** складений індекс у `Task.Meta.indexes`:
`Index(fields=["status", "priority", "-created_at"], name="task_status_prio_created_idx")` — два поля рівності + поле сортування, тож сортування не потрібне, а `LIMIT 10` зупиняється після 10 рядків індексу.

**Демонстрація:**

```powershell
$env:SQLITE_PATH="bench.sqlite3"          # окрема БД, щоб не засмічувати основну
python manage.py migrate
python manage.py benchmark_queries --rows 200000
python manage.py benchmark_queries --cleanup
```

Команда генерує дані, показує `EXPLAIN` і медіану часу **до** (індекс тимчасово видаляється) та **після** створення індексу, друкує підсумок із коефіцієнтом прискорення. Для PostgreSQL використовується `EXPLAIN ANALYZE`. Вставте свій вивід у звіт/PR як доказ вимірюваного покращення.

Очікувана зміна плану (SQLite):
```
ДО:    SCAN tracker_task  +  USE TEMP B-TREE FOR ORDER BY
ПІСЛЯ: SEARCH tracker_task USING INDEX task_status_prio_created_idx (status=? AND priority=?)
```

## 5. Гілка stage-4 на GitHub

```powershell
git checkout main                  # або stage-3, якщо етапи йдуть послідовно
git pull
git checkout -b stage-4
# скопіюйте/розпакуйте файли етапу 4 у корінь репозиторію, потім:
git status                         # переконайтесь, що .env та db.sqlite3 НЕ в списку
git add .
git commit -m "Stage 4: background jobs, external API client with cache, env config, DB index"
git push -u origin stage-4
```

Далі на GitHub: **Compare & pull request** → base `main` (або `stage-3`) ← compare `stage-4`.


---

# Етап 5. Автентифікація на основі JWT

## Реалізовано

- Реєстрація через `POST /api/auth/register/`. Пароль хешується функцією Django `make_password` (PBKDF2); відкритий пароль у БД не записується.
- Вхід через `POST /api/auth/login/` — повертає JWT Access та Refresh.
- Захист API через `JWTAuthentication` і глобальний `IsAuthenticated`. Публічні винятки: `/api/health/`, `/api/auth/register/`, `/api/auth/login/`, `/api/auth/refresh/`.
- `POST /api/auth/refresh/` перевіряє Refresh JWT, відкликає використаний refresh та видає нову пару токенів (rotation).
- `POST /api/auth/logout/` вимагає Access JWT і Refresh JWT, відкликає обидва токени поточного сеансу.
- Таблиця `AuthToken` зберігає `jti`, тип, користувача, строк дії та час відкликання. Це дозволяє негайно відхиляти відкликані токени.

## Запуск (Windows / VS Code)

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.dev.example .env
python manage.py migrate
python manage.py test tracker
python manage.py runserver
```

Swagger UI: http://127.0.0.1:8000/api/docs/

## Повний цикл перевірки

1. Реєстрація:

```http
POST /api/auth/register/
Content-Type: application/json

{"email":"demo@example.com","display_name":"Demo","password":"StrongPass123"}
```

2. Вхід:

```http
POST /api/auth/login/
Content-Type: application/json

{"email":"demo@example.com","password":"StrongPass123"}
```

Збережіть `access` та `refresh` з відповіді.

3. Захищений endpoint — передавайте заголовок:

```http
Authorization: Bearer <access>
```

Наприклад, `GET /api/projects/`. Без токена або з недійсним/простроченим токеном API повертає `401 Unauthorized`.

4. Оновлення:

```http
POST /api/auth/refresh/
Content-Type: application/json

{"refresh":"<refresh>"}
```

Старий Refresh Token після успішного оновлення відкликається. Використовуйте нову пару з відповіді.

5. Вихід (потрібні заголовок `Authorization: Bearer <access>` і тіло):

```http
POST /api/auth/logout/
Content-Type: application/json

{"refresh":"<refresh>"}
```

Після виходу поточний Access і Refresh токени відкликані.

## Налаштування JWT

- `JWT_SECRET` — секрет підпису; у production задайте довгий випадковий секрет через змінну оточення, не зберігайте його в Git.
- `JWT_ACCESS_TTL_MINUTES` — строк дії Access (за замовчуванням 15 хв).
- `JWT_REFRESH_TTL_DAYS` — строк дії Refresh (за замовчуванням 7 днів).
- Алгоритм підпису: HS256.

## Тести етапу 5

`tracker/test_stage5.py` перевіряє хешування пароля, заборону доступу без токена, доступ із валідним Access, ротацію Refresh, повторне використання відкликаного Refresh, вихід і відхилення дубльованої реєстрації.

**Примітка щодо сумісності:** у проєкті використовується власна модель `tracker.User`, а не стандартна Django-модель користувача. Тому JWT автентифікація реалізована окремим DRF authentication class і прив'язана до цієї моделі. Паролі хешуються стандартним механізмом Django.


Інструкція створення гілки GitHub: див. [GITHUB_STAGE5.md](GITHUB_STAGE5.md). Звіт до здачі: [REPORT_STAGE5.md](REPORT_STAGE5.md).


## Етап 6 — RBAC та веббезпека

Реалізацію, опис і тест-кейси див. у `REPORT_STAGE6.md` та `tracker/test_stage6.py`.

### Перший адміністратор
Після реєстрації першого користувача призначте йому роль адміністратора з консолі Django:

```powershell
python manage.py shell -c "from tracker.models import User; u=User.objects.get(email='your@email.com'); u.role='Admin'; u.save(update_fields=['role'])"
```

Не відкривайте зміну ролей для звичайного користувача через публічну реєстрацію.

### Swagger JWT
Відкрийте `/api/docs/`, натисніть `Authorize`, вставте значення `access` із відповіді `/api/auth/login/` та підтвердіть. Swagger додаватиме `Authorization: Bearer <access>` до запитів.

### CORS та HTTPS
У `.env` вкажіть `CORS_ALLOWED_ORIGINS` — точний origin frontend (схема + домен + порт, без шляху). У production також задайте `DJANGO_ENV=prod`, `DJANGO_DEBUG=false`, `DJANGO_HTTPS_ONLY=true`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_SECRET_KEY`, `JWT_SECRET`, `CSRF_TRUSTED_ORIGINS`. HTTPS має завершуватися на reverse proxy з коректним `X-Forwarded-Proto: https`.


---

# Етап 7 — OAuth, керування секретами та валідація

## Google OAuth 2.0 / OpenID Connect

Реалізовано Authorization Code Flow із серверним обміном authorization code на токени. `state` підписується Django signing, має TTL 10 хвилин і одноразово зберігається в кеші; `nonce` перевіряється у перевіреному Google ID token. ID token перевіряється через Google tokeninfo: `aud`, `iss`, `exp`, `nonce`, `email_verified`. Клієнтський секрет ніколи не передається браузеру.

1. У Google Cloud Console створіть OAuth Client ID типу Web application.
2. Додайте Authorized redirect URI: `http://127.0.0.1:8000/api/auth/google/callback/` (локально) або ваш HTTPS callback у production.
3. Заповніть `.env`: `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI`.
4. Перезапустіть сервер.
5. `GET /api/auth/google/authorize/` повертає `authorization_url`. Перенаправте браузер на цю адресу.
6. Google повертає браузер на callback з `code` та `state`; callback завершує обмін і повертає JSON з `user`, `access`, `refresh`.
7. Передавайте `Authorization: Bearer <access>` до захищених endpoint-ів. Refresh token оновлюється через `/api/auth/refresh/`.

Для інтеграції з SPA зручно отримати URL через `GET /api/auth/google/authorize/`, а callback URL зареєструвати в Google. Для production обов'язково використовуйте HTTPS та точний redirect URI. Якщо Google OAuth credentials не задані, endpoint повертає 503, а не імітує успішний вхід.

### Демонстрація токена та файлів у Swagger

1. Відкрийте `http://127.0.0.1:8000/api/docs/`.
2. Для локального входу виконайте `POST /api/auth/login/` або завершіть Google OAuth.
3. Скопіюйте `access` із JSON-відповіді.
4. Натисніть **Authorize** та вставте лише значення access token (без слова `Bearer`, якщо Swagger використовує HTTP Bearer scheme).
5. Виконайте `POST /api/files/upload/` як `multipart/form-data`: `task` — ID задачі, `file` — файл PNG/JPEG/PDF/TXT до 5 MiB.
6. Для завантаження результату використайте `GET /api/files/{id}/download/`.

Приклад завантаження через PowerShell:

```powershell
curl.exe -X POST http://127.0.0.1:8000/api/files/upload/ `
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN" `
  -F "task=1" -F "file=@.\\notes.txt"
```

## Поля, файли та захист від mass assignment

- Реєстрація приймає лише `email`, `display_name`, `password`; передані клієнтом `role`, `id` та інші зайві поля не використовуються. Роль нового користувача завжди `Member`.
- Роль доступна для адміністрування лише через захищений `UserViewSet` (роль `Admin`).
- `Project.owner`, автор коментаря та системні поля є read-only/визначаються сервером.
- `AttachmentSerializer` не дозволяє змінювати `storage_path`, `size_bytes`, `content_type` і системні поля напряму.
- Завантаження файлів: PNG/JPEG/PDF/TXT, максимум 5 MiB; перевіряється MIME та сигнатура початку файлу. Ім'я нормалізується через basename.
- Максимальний HTTP body — 7 MiB; обмежено кількість multipart-полів і файлів. Middleware відхиляє завеликі запити кодом 413 до парсингу.
- Невідомі помилки сервера повертають загальне Problem Details повідомлення; traceback та SQL не повертаються клієнту, подробиці лишаються в серверних логах.

## Секрети та ротація

Секрети не зберігаються у вихідному коді або Git. Локально використовуйте `.env` (вже в `.gitignore`), у production — менеджер секретів платформи/CI або захищені environment variables з обмеженим доступом. Не використовуйте прикладні значення з `.env.*.example`.

Секрети: `DJANGO_SECRET_KEY`, `JWT_SECRET`, `GOOGLE_CLIENT_SECRET`, пароль БД. Для production задайте різні випадкові значення, обмежте доступ до них, не друкуйте їх у логах і не передавайте у frontend. Ротація: створити нове значення у secret manager, оновити deployment environment, перезапустити інстанси, перевірити health/login, відкликати старе значення. Після компрометації JWT secret слід примусово завершити всі сесії/відкликати токени та замінити секрет. Для Google — створити новий client secret у Google Cloud Console, оновити конфігурацію, перевірити callback і відкликати старий secret.

## Ліміти та перевірка

- `DATA_UPLOAD_MAX_MEMORY_SIZE=7340032` (7 MiB за замовчуванням).
- `DATA_UPLOAD_MAX_NUMBER_FIELDS=1000`, `DATA_UPLOAD_MAX_NUMBER_FILES=10`.
- `FILE_UPLOAD_MAX_MEMORY_SIZE=2097152` (порогове значення для потокового/тимчасового зберігання; це не ліміт дозволеного файлу).
- Файл: максимум 5 MiB.

Запустити всі тести:

```powershell
python manage.py test tracker
```

Тести етапу 7:

```powershell
python manage.py test tracker.test_stage7
```

Звіт і чек-лист: `REPORT_STAGE7.md`.
