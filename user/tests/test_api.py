from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

REGISTER_URL = reverse("user:register")
ME_URL = reverse("user:me")


class RegistrationTests(APITestCase):
    def register(self, **kwargs):
        data = {
            "username": "passenger",
            "email": "passenger@example.com",
            "password": "Fly-high-2026",
        }
        return self.client.post(REGISTER_URL, {**data, **kwargs})

    def test_register_user(self):
        response = self.register()
        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED
        )
        self.assertNotIn("password", response.data)
        user = get_user_model().objects.get()
        self.assertTrue(user.check_password("Fly-high-2026"))

    def test_weak_password_is_rejected(self):
        response = self.register(password="12345")
        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

    def test_cannot_register_as_staff(self):
        response = self.register(is_staff=True)
        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED
        )
        user = get_user_model().objects.get()
        self.assertFalse(user.is_staff)

    def test_email_is_case_insensitive(self):
        self.register(email="User@Example.com")
        user = get_user_model().objects.get()
        self.assertEqual(user.email, "user@example.com")
        response = self.register(
            username="other", email="USER@example.com"
        )
        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )
        self.assertIn("email", response.data)
