from unittest import mock

from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from task.throttle import LOGIN_IP, LOGIN_USER


class LoginThrottleTests(TestCase):
    PASSWORD = "Str0ng!Pass1"

    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user("sara", password=self.PASSWORD)

    def _login(self, username, password):
        return self.client.post(
            reverse("login"), {"username": username, "password": password}
        )

    def test_successful_login_redirects(self):
        response = self._login("sara", self.PASSWORD)
        self.assertEqual(response.status_code, 302)
        self.assertIn("_auth_user_id", self.client.session)

    def test_blocked_after_too_many_failures(self):
        for _ in range(LOGIN_USER.limit):
            self.assertEqual(self._login("sara", "bad").status_code, 200)

        # حتی رمز درست هم وقتی مسدود است پذیرفته نمی‌شود
        response = self._login("sara", self.PASSWORD)
        self.assertEqual(response.status_code, 429)
        self.assertContains(response, "تلاش‌های ناموفق زیاد بود", status_code=429)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_unknown_user_gets_the_same_lockout(self):
        for _ in range(LOGIN_USER.limit):
            self.assertEqual(self._login("ghost", "bad").status_code, 200)
        self.assertEqual(self._login("ghost", "bad").status_code, 429)

    def test_successful_login_resets_user_counter(self):
        for _ in range(LOGIN_USER.limit - 1):
            self._login("sara", "bad")
        self.assertEqual(self._login("sara", self.PASSWORD).status_code, 302)
        self.client.logout()

        for _ in range(LOGIN_USER.limit - 1):
            self.assertEqual(self._login("sara", "bad").status_code, 200)

    def test_ip_limit_applies_across_usernames(self):
        with mock.patch.object(LOGIN_IP, "limit", 2):
            self._login("a1", "x")
            self._login("a2", "x")
            self.assertEqual(self._login("a3", "x").status_code, 429)
