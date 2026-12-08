# Створення гілки stage-5 у GitHub

Архів містить готові файли етапу 5, але не містить `.git` і не має підключення до вашого GitHub-репозиторію. Щоб створити віддалену гілку саме у вашому репозиторії, відкрийте PowerShell у папці вашого клонованого репозиторію та виконайте:

```powershell
git status
git switch main
git pull origin main
git switch -c stage-5
```

Скопіюйте вміст папки `Development-of-client-server-applications-stage-5` у корінь клонованого репозиторію (погодьте заміну файлів). Потім:

```powershell
git status
git add .
git commit -m "Stage 5: JWT authentication and token refresh"
git push -u origin stage-5
```

На GitHub відкрийте репозиторій → **Compare & pull request** → створіть Pull Request з `stage-5` у `main` (або у гілку, з якої у вас продовжуються етапи).

Якщо попередній етап у вашому репозиторії знаходиться в гілці `stage-4`, замість `main` у перших двох командах використайте `stage-4`:

```powershell
git switch stage-4
git pull origin stage-4
git switch -c stage-5
```

Переконайтеся, що `.env`, `db.sqlite3`, `.venv` та `media/` не додаються до коміту.
