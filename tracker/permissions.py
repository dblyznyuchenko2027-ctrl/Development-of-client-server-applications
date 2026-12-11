from rest_framework.permissions import BasePermission, SAFE_METHODS


def is_admin(user):
    return bool(user and user.is_authenticated and user.role == "Admin")


def is_manager(user):
    return bool(user and user.is_authenticated and user.role in ("Admin", "ProjectManager"))


def project_for_object(obj):
    if hasattr(obj, "project_id"):
        return obj.project
    if hasattr(obj, "task_id"):
        return obj.task.project
    if hasattr(obj, "task") and hasattr(obj.task, "project"):
        return obj.task.project
    return obj if hasattr(obj, "owner_id") else None


class IsAdmin(BasePermission):
    message = "Ця дія доступна лише адміністратору."
    def has_permission(self, request, view):
        return is_admin(request.user)


class IsAdminOrManager(BasePermission):
    message = "Ця дія доступна адміністратору або менеджеру проєкту."
    def has_permission(self, request, view):
        return is_manager(request.user)


class ProjectParticipantPermission(BasePermission):
    """Дозволяє доступ лише учаснику проєкту, його власнику або адміністратору."""
    message = "У вас немає доступу до цього проєкту."

    def has_permission(self, request, view):
        # Спочатку обов'язково перевіряємо автентифікацію.
        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(self, request, view, obj):
        if is_admin(request.user):
            return True

        project = project_for_object(obj)
        if project is None:
            return False

        return (
            project.owner_id == request.user.id
            or project.members.filter(pk=request.user.pk).exists()
        )



class ProjectManagerOrOwnerPermission(BasePermission):
    message = "Змінювати цей ресурс може лише адміністратор, менеджер або власник проєкту."
    def has_object_permission(self, request, view, obj):
        if is_admin(request.user):
            return True
        project = project_for_object(obj)
        if project is None:
            return False
        return project.owner_id == request.user.id or request.user.role == "ProjectManager"


class IsAdminOrSelf(BasePermission):
    message = "Можна переглядати або змінювати лише власний профіль."
    def has_object_permission(self, request, view, obj):
        return is_admin(request.user) or obj.pk == request.user.pk
