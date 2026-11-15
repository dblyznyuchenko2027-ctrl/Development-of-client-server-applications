from django.test import TestCase
from rest_framework.test import APIClient
from .models import User, Project, AuthToken


class JWTAuthenticationTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.register = self.client.post("/api/auth/register/", {
            "email": "jwt@example.com", "display_name": "JWT User", "password": "StrongPass123"
        }, format="json")
        self.assertEqual(self.register.status_code, 201)
        self.user = User.objects.get(email="jwt@example.com")

    def login(self):
        response = self.client.post("/api/auth/login/", {
            "email": "jwt@example.com", "password": "StrongPass123"
        }, format="json")
        self.assertEqual(response.status_code, 200)
        return response.data

    def test_password_is_hashed(self):
        self.assertNotEqual(self.user.password, "StrongPass123")
        self.assertTrue(self.user.password.startswith("pbkdf2_"))

    def test_login_and_protected_endpoint(self):
        denied = self.client.get("/api/projects/")
        self.assertEqual(denied.status_code, 401)
        tokens = self.login()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
        self.assertEqual(self.client.get("/api/projects/").status_code, 200)

    def test_refresh_rotates_refresh_token(self):
        tokens = self.login()
        refreshed = self.client.post("/api/auth/refresh/", {
            "refresh": tokens["refresh"]
        }, format="json")
        self.assertEqual(refreshed.status_code, 200)
        self.assertNotEqual(refreshed.data["refresh"], tokens["refresh"])
        replay = self.client.post("/api/auth/refresh/", {
            "refresh": tokens["refresh"]
        }, format="json")
        self.assertEqual(replay.status_code, 401)

    def test_logout_revokes_access_and_refresh(self):
        tokens = self.login()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
        response = self.client.post("/api/auth/logout/", {
            "refresh": tokens["refresh"]
        }, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.get("/api/projects/").status_code, 401)
        refresh_again = self.client.post("/api/auth/refresh/", {
            "refresh": tokens["refresh"]
        }, format="json")
        self.assertEqual(refresh_again.status_code, 401)

    def test_duplicate_registration_rejected(self):
        response = self.client.post("/api/auth/register/", {
            "email": "jwt@example.com", "display_name": "Other", "password": "StrongPass123"
        }, format="json")
        self.assertEqual(response.status_code, 400)
