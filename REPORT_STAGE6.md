# Звіт. Етап 6 — Авторизація та захист від типових атак

## Реалізовано
- RBAC із ролями `Admin`, `ProjectManager`, `Member`.
- Керування користувачами доступне лише адміністратору.
- Створення проєктів доступне адміністратору та менеджеру; власник проєкту визначається сервером.
- Доступ до проєктів, задач, коментарів, файлів і фонових звітів обмежено власником/учасниками проєкту.
- Автор коментаря визначається з JWT-користувача, а не з довільного поля запиту.
- Відповіді DRF розмежовують `401 Unauthorized` (немає/недійсний токен) і `403 Forbidden` (користувач автентифікований, але не має ролі/дозволу).
- Додано CORS allowlist через `CORS_ALLOWED_ORIGINS`; credentials вимкнено, оскільки JWT передається в `Authorization: Bearer`.
- Додано production HTTPS redirect, secure cookies, HSTS, `X-Content-Type-Options`, `X-Frame-Options`, Referrer-Policy.
- Для Swagger/OpenAPI додано HTTP Bearer JWT security scheme — кнопка `Authorize`.
- CSRF: API використовує stateless JWT у заголовку `Authorization`, який браузер не додає автоматично до сторонніх запитів. Тому CSRF-токен для цих API-запитів не потрібен. Django CSRF middleware залишається активним для session/admin та cookie-based сценаріїв.
- SQL-ін'єкції: доступ до БД виконується через Django ORM та параметризовані запити; не використовується конкатенація SQL.
- XSS: API повертає JSON; не вставляє користувацькі дані як HTML. Клієнт має виводити текст через безпечне текстове екранування, не через `innerHTML`.
- Додано `tracker/test_stage6.py` з перевірками ролей, власності та статусів доступу.

## Налаштування
1. Встановити залежності: `pip install -r requirements.txt`.
2. Першого адміністратора призначити через Django shell (команда наведена в README); не дозволяти самостійно передавати роль під час реєстрації.\n3. У `.env` задати точний `CORS_ALLOWED_ORIGINS` frontend-origin.
4. Для production задати `DJANGO_ENV=prod`, `DJANGO_DEBUG=false`, `DJANGO_HTTPS_ONLY=true`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_SECRET_KEY`, окремий довгий `JWT_SECRET`, а також HTTPS reverse proxy.
5. Застосувати міграції: `python manage.py migrate`.
6. Перевірити: `python manage.py test tracker.test_stage6`.

## Демонстрація токена у Swagger
1. Запустити сервер та відкрити `/api/docs/`.
2. Виконати `POST /api/auth/login/` і скопіювати значення `access`.
3. Натиснути `Authorize` у верхній частині Swagger UI.
4. Вставити access token у поле Bearer та підтвердити `Authorize`.
5. Виконати захищений endpoint. Для завершення натиснути `Logout` у вікні авторизації або скористатися `/api/auth/logout/` з access та refresh токенами.

> Важливо: не вставляйте токен зі словом `Bearer`, якщо Swagger просить лише значення токена; HTTP Bearer scheme додасть префікс автоматично.
