from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .auth_views import RegisterView, LoginView, RefreshView, LogoutView
from .oauth_views import GoogleAuthorizeView, GoogleCallbackView
from .views import HealthView, UserViewSet, ProjectViewSet, TaskViewSet, CommentViewSet, AttachmentViewSet, ProjectTaskView, TaskCommentView, FileUploadView, FileDownloadView, JobViewSet, HolidaysView
router=DefaultRouter()
router.register("users",UserViewSet)
router.register("projects",ProjectViewSet)
router.register("tasks",TaskViewSet)
router.register("comments",CommentViewSet)
router.register("attachments",AttachmentViewSet)
router.register("jobs",JobViewSet)
urlpatterns=[
    path("auth/google/authorize/", GoogleAuthorizeView.as_view(), name="google-authorize"),
    path("auth/google/callback/", GoogleCallbackView.as_view(), name="google-callback"),
    path("auth/register/", RegisterView.as_view(), name="auth-register"),
    path("auth/login/", LoginView.as_view(), name="auth-login"),
    path("auth/refresh/", RefreshView.as_view(), name="auth-refresh"),
    path("auth/logout/", LogoutView.as_view(), name="auth-logout"),
    path("files/upload/", FileUploadView.as_view(), name="file-upload"),
    path("files/<int:attachment_id>/download/", FileDownloadView.as_view(), name="file-download"),
    path("health/",HealthView.as_view()),
    path("external/holidays/",HolidaysView.as_view(),name="external-holidays"),
    path("projects/<int:project_id>/tasks/",ProjectTaskView.as_view()),
    path("tasks/<int:task_id>/comments/",TaskCommentView.as_view()),
    path("",include(router.urls)),
]
