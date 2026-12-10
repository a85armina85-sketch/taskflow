from unittest import mock

from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from task.models import UserProfile
from task.throttle import RESET_ANSWER_IP, RESET_ANSWER_USER, RESET_START_IP


class ResetThrottleTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user("victim", password="Old!Passw0rd1")
        profile = UserProfile(user=self.user, security_question="pet")
        profile.set_security_answer("secret")
        profile.save()

    def _start(self, username):
        return self.client.post(reverse("forgot_password"), {"username": username})

    def _answer(self, answer):
        return self.client.post(reverse("reset_password"), {"security_answer": answer})

    def test_real_user_is_blocked_after_too_many_wrong_answers(self):
        self._start("victim")
        for _ in range(RESET_ANSWER_USER.limit):
            self.assertEqual(self._answer("wrong").status_code, 200)

        # حتی جواب درست هم وقتی مسدود است پذیرفته نمی‌شود
        response = self._answer("secret")
        self.assertEqual(response.status_code, 429)
        self.assertNotIn("reset_verified", self.client.session)

    def test_unknown_user_gets_the_same_lockout(self):
        self._start("ghost")
        for _ in range(RESET_ANSWER_USER.limit):
            self.assertEqual(self._answer("wrong").status_code, 200)
        self.assertEqual(self._answer("anything").status_code, 429)

    def test_correct_answer_resets_user_counter(self):
        self._start("victim")
        for _ in range(RESET_ANSWER_USER.limit - 1):
            self._answer("wrong")
        self.assertEqual(self._answer("secret").status_code, 302)

        # بعد از موفقیت، شمارنده‌ی این کاربر از صفر شروع می‌شود
        self._start("victim")
        for _ in range(RESET_ANSWER_USER.limit - 1):
            self.assertEqual(self._answer("wrong").status_code, 200)

    def test_start_is_limited_per_ip(self):
        for i in range(RESET_START_IP.limit):
            self.assertEqual(self._start(f"user{i}").status_code, 302)

        response = self._start("another")
        self.assertEqual(response.status_code, 429)
        self.assertNotIn("reset_user_id", self.client.session)
        self.assertNotIn("reset_fake_username", self.client.session)

    def test_answers_are_limited_per_ip_across_usernames(self):
        # سقف آی‌پی را کم می‌کنیم تا تست سریع بماند
        with mock.patch.object(RESET_ANSWER_IP, "limit", 2):
            self._start("a1")
            self._answer("x")
            self._start("a2")
            self._answer("x")

            self._start("a3")
            self.assertEqual(self._answer("x").status_code, 429)
