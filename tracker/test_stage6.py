from django.test import TestCase, override_settings
from rest_framework.test import APIClient
from .models import User, Project, Task


class Stage6SecurityTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin = User.objects.create(email="admin6@example.com", display_name="Admin", role=User.Role.ADMIN)
        self.manager = User.objects.create(email="manager6@example.com", display_name="Manager", role=User.Role.PROJECT_MANAGER)
        self.member = User.objects.create(email="member6@example.com", display_name="Member", role=User.Role.MEMBER)
        self.other = User.objects.create(email="other6@example.com", display_name="Other", role=User.Role.MEMBER)
        self.project = Project.objects.create(name="Private project", owner=self.manager)
        self.project.members.add(self.member)
        self.task = Task.objects.create(title="Private task", project=self.project, assignee=self.member)

    def test_unauthenticated_request_is_401(self):
        self.assertEqual(self.client.get("/api/users/").status_code, 401)

    def test_authenticated_non_admin_is_403_for_user_management(self):
        self.client.force_authenticate(self.member)
        self.assertEqual(self.client.get("/api/users/").status_code, 403)

    def test_admin_can_manage_users(self):
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.get("/api/users/").status_code, 200)

    def test_member_can_access_project_as_member(self):
        self.client.force_authenticate(self.member)
        self.assertEqual(self.client.get(f"/api/projects/{self.project.pk}/").status_code, 200)

    def test_other_user_cannot_read_foreign_task(self):
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.get(f"/api/tasks/{self.task.pk}/").status_code, 404)

    def test_member_cannot_create_project(self):
        self.client.force_authenticate(self.member)
        self.assertEqual(self.client.post("/api/projects/", {"name": "Forbidden"}, format="json").status_code, 403)

    def test_manager_can_create_project_and_is_assigned_as_owner(self):
        self.client.force_authenticate(self.manager)
        response = self.client.post("/api/projects/", {"name": "Owned by manager"}, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["owner"], self.manager.pk)

    @override_settings(CORS_ALLOWED_ORIGINS=["https://client.example"])
    def test_cors_preflight_allows_configured_frontend(self):
        response = self.client.options(
            "/api/health/",
            HTTP_ORIGIN="https://client.example",
            HTTP_ACCESS_CONTROL_REQUEST_METHOD="POST",
            HTTP_ACCESS_CONTROL_REQUEST_HEADERS="authorization,content-type",
        )
        self.assertEqual(response.status_code, 204)
        self.assertEqual(response["Access-Control-Allow-Origin"], "https://client.example")
