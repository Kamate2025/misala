from django.test import TestCase

from .models import User


class SignInTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="signin@example.test",
            password="Secure-test-password-2026",
        )

    def test_password_sign_in_does_not_require_a_challenge(self):
        response = self.client.post(
            "/api/auth/login/",
            {"email": self.user.email, "password": "Secure-test-password-2026"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["user"]["email"], self.user.email)
        self.assertIn("_auth_user_id", self.client.session)

    def test_legacy_challenge_endpoint_is_removed(self):
        response = self.client.get("/api/auth/challenge/")

        self.assertEqual(response.status_code, 404)

    def test_invalid_password_does_not_create_a_session(self):
        response = self.client.post(
            "/api/auth/login/",
            {"email": self.user.email, "password": "incorrect-password"},
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["detail"], "Incorrect email or password.")
        self.assertNotIn("_auth_user_id", self.client.session)
