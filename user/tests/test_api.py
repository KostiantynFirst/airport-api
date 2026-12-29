from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.response import Response
from rest_framework.test import APITestCase

REGISTER_URL = reverse("user:register")
ME_URL = reverse("user:me")


class RegistrationTests(APITestCase):
    def register(self, **kwargs) -> Response:
        data = {
            "username": "passenger",
            "email": "passenger@example.com",
            "password": "Fly-high-2026",
        }
        return self.client.post(REGISTER_URL, {**data, **kwargs})

    def test_register_user(self) -> None:
        response = self.register()
        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED
        )
        self.assertNotIn("password", response.data)
        user = get_user_model().objects.get()
        self.assertTrue(user.check_password("Fly-high-2026"))

    def test_weak_password_is_rejected(self) -> None:
        response = self.register(password="12345")
        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

    def test_cannot_register_as_staff(self) -> None:
        response = self.register(is_staff=True)
        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED
        )
        user = get_user_model().objects.get()
        self.assertFalse(user.is_staff)

    def test_email_is_case_insensitive(self) -> None:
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


class ManageUserTests(APITestCase):
    def setUp(self) -> None:
        self.user = get_user_model().objects.create_user(
            "passenger",
            email="passenger@example.com",
            password="Fly-high-2026",
        )
        self.client.force_authenticate(self.user)

    def test_anonymous_has_no_access(self) -> None:
        self.client.force_authenticate(None)
        response = self.client.get(ME_URL)
        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED
        )

    def test_get_profile(self) -> None:
        response = self.client.get(ME_URL)
        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )
        self.assertEqual(response.data["username"], "passenger")

    def test_update_email(self) -> None:
        response = self.client.patch(
            ME_URL, {"email": "New@Example.com"}
        )
        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, "new@example.com")

    def test_update_password(self) -> None:
        response = self.client.patch(
            ME_URL, {"password": "Fly-super-high-2027"}
        )
        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )
        self.user.refresh_from_db()
        self.assertTrue(
            self.user.check_password("Fly-super-high-2027")
        )
