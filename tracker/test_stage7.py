from django.test import TestCase, override_settings
from rest_framework.test import APIClient
from .models import User, Project, Task, Attachment


class Stage7InputSecurityTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create(email="stage7@example.com", display_name="Stage 7")
        self.client.force_authenticate(self.user)

    def test_registration_ignores_role_mass_assignment(self):
        client = APIClient()
        response = client.post("/api/auth/register/", {
            "email": "attacker@example.com", "display_name": "Attacker",
            "password": "StrongPass123", "role": "Admin"
        }, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(User.objects.get(email="attacker@example.com").role, User.Role.MEMBER)

    def test_user_api_rejects_non_admin_mass_assignment(self):
        response = self.client.patch(f"/api/users/{self.user.pk}/", {"role": "Admin"}, format="json")
        self.assertEqual(response.status_code, 403)

    def test_attachment_metadata_endpoint_is_read_only(self):
        task = Task.objects.create(title="T", project=Project.objects.create(name="P", owner=self.user))
        attachment = Attachment.objects.create(task=task, file_name="safe.txt",
            content_type="text/plain", size_bytes=1, storage_path="attachments/safe.txt")
        response = self.client.patch(f"/api/attachments/{attachment.pk}/",
            {"storage_path": "../../secrets.env", "size_bytes": 999999}, format="json")
        self.assertEqual(response.status_code, 405)
        attachment.refresh_from_db()
        self.assertEqual(attachment.storage_path, "attachments/safe.txt")
        self.assertEqual(attachment.size_bytes, 1)

    @override_settings(DATA_UPLOAD_MAX_MEMORY_SIZE=32)
    def test_oversized_content_length_is_rejected(self):
        response = self.client.post("/api/health/", data=b"x" * 64,
            content_type="application/octet-stream", HTTP_CONTENT_LENGTH="64")
        self.assertEqual(response.status_code, 413)

    def test_google_authorize_requires_configuration(self):
        with override_settings(GOOGLE_CLIENT_ID="", GOOGLE_CLIENT_SECRET="", GOOGLE_REDIRECT_URI=""):
            response = APIClient().get("/api/auth/google/authorize/")
        self.assertEqual(response.status_code, 503)
