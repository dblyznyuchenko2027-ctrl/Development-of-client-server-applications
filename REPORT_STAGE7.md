# Звіт. Етап 7 — Зовнішня автентифікація, секрети та валідація

## Реалізовано

### OAuth 2.0 / OpenID Connect
- Google Authorization Code Flow: `GET /api/auth/google/authorize/` та `GET /api/auth/google/callback/`.
- Обмін authorization code на token виконується backend-ом; `GOOGLE_CLIENT_SECRET` не потрапляє у браузер.
- `state` підписаний, обмежений 10 хвилинами та одноразовий через cache; `nonce` перевіряється.
- ID token перевіряється через Google tokeninfo за `aud`, `iss`, `exp`, `nonce` та `email_verified`.
- Після успіху повертається локальний JWT access/refresh. Новий OAuth-профіль отримує роль `Member`.
- Без credentials endpoint авторизації повертає 503.

### Керування секретами
- `DJANGO_SECRET_KEY`, `JWT_SECRET`, `GOOGLE_CLIENT_SECRET`, DB credentials винесені в environment.
- `.env` ігнорується Git; у репозиторії лише шаблони без секретних значень.
- Описано ротацію, доступ, production secret manager та реагування на компрометацію.

### Валідація та захист
- Максимальний розмір HTTP body — 7 MiB; файли — до 5 MiB.
- Обмежено кількість multipart полів/файлів.
- Для файлів перевіряються дозволений MIME та сигнатура; шлях зберігання формується сервером.
- Захист mass assignment: реєстрація не приймає роль; власник проєкту й автор коментаря серверні; метадані та storage path вкладень read-only.
- Невідомі серверні помилки повертають безпечний Problem Details без внутрішніх деталей; traceback лишається в серверному логуванні.

## Endpoint-и
| Метод | Endpoint | Призначення |
|---|---|---|
| GET | `/api/auth/google/authorize/` | Отримати Google authorization URL |
| GET | `/api/auth/google/callback/?code=...&state=...` | Callback Authorization Code Flow |
| POST | `/api/auth/refresh/` | Ротація JWT refresh |
| POST | `/api/files/upload/` | Завантаження перевіреного файлу |

## Чек-лист перед здачею
- [ ] Створити Google OAuth client та додати точний redirect URI.
- [ ] Заповнити `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI` у `.env`/secret manager.
- [ ] Перевірити повний вхід Google та захищений endpoint із Bearer access.
- [ ] Перевірити, що старий refresh token після ротації не працює.
- [ ] Перевірити відхилення файлу понад 5 MiB та непідтримуваного формату.
- [ ] Перевірити, що `role`, `owner`, `author`, `storage_path` не можна призначити довільним запитом.
- [ ] Запустити `python manage.py test tracker`.
- [ ] У production увімкнути HTTPS та зберігати секрети у secret manager/environment, а не в `.env` у репозиторії.

## Примітка
Фактичний зовнішній вхід потребує створення OAuth credentials у Google Cloud Console. Кодова частина готова, але реальний Google sign-in не може бути перевірений без Client ID/Client Secret і зареєстрованого redirect URI.
