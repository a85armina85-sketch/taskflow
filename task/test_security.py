from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from task.forms import RegisterForm
from task.models import UserProfile
from task.security import normalize_answer
from task.views import ResetPasswordView


class NormalizeAnswerTests(TestCase):
    def test_case_and_spaces_are_ignored(self):
        self.assertEqual(normalize_answer("  Mi Mi "), "mimi")

    def test_arabic_letters_and_digits_are_unified(self):
        self.assertEqual(normalize_answer("ياسمن"), normalize_answer("یاسمن"))
        self.assertEqual(normalize_answer("۱۲۳"), "123")


class SecurityAnswerHashingTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("sara", password="Str0ng!Pass")
        self.profile = UserProfile(user=self.user, security_question="pet")
        self.profile.set_security_answer("  Mimi  ")
        self.profile.save()

    def test_answer_is_not_stored_in_plaintext(self):
        self.assertNotIn("mimi", self.profile.security_answer.lower())
        # فرمت هش جنگو: algorithm$salt$hash
        self.assertIn("$", self.profile.security_answer)

    def test_check_is_case_and_space_insensitive(self):
        self.assertTrue(self.profile.check_security_answer("MIMI"))
        self.assertTrue(self.profile.check_security_answer(" mi mi "))
        self.assertFalse(self.profile.check_security_answer("momo"))

    def test_reset_view_accepts_only_correct_answer(self):
        session = self.client.session
        session["reset_user_id"] = self.user.id
        session.save()

        response = self.client.post(
            reverse("reset_password"), {"security_answer": "wrong"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("reset_verified", self.client.session)

        response = self.client.post(
            reverse("reset_password"), {"security_answer": " MIMI "}
        )
        self.assertRedirects(
            response, reverse("set_new_password"), fetch_redirect_response=False
        )
        self.assertEqual(self.client.session.get("reset_verified"), self.user.id)


class RegisterFormTests(TestCase):
    def _data(self, answer):
        return {
            "username": "newuser",
            "password1": "Zx9!kLm2Qw",
            "password2": "Zx9!kLm2Qw",
            "security_question": "city",
            "security_answer": answer,
        }

    def test_register_form_stores_hashed_answer(self):
        form = RegisterForm(data=self._data("Tehran"))
        self.assertTrue(form.is_valid(), form.errors)
        profile = form.save().profile
        self.assertNotIn("tehran", profile.security_answer.lower())
        self.assertTrue(profile.check_security_answer(" TEHRAN "))

    def test_register_form_rejects_too_short_answer(self):
        form = RegisterForm(data=self._data("ab"))
        self.assertFalse(form.is_valid())
        self.assertIn("security_answer", form.errors)


class PasswordResetFlowTests(TestCase):
    NEW_PASSWORD = "N3w!Passw0rd"

    def setUp(self):
        self.victim = User.objects.create_user("victim", password="Old!Passw0rd1")
        victim_profile = UserProfile(user=self.victim, security_question="pet")
        victim_profile.set_security_answer("secret")
        victim_profile.save()

        self.attacker = User.objects.create_user("attacker", password="Att!Passw0rd1")
        attacker_profile = UserProfile(user=self.attacker, security_question="city")
        attacker_profile.set_security_answer("mine")
        attacker_profile.save()

        self.no_profile = User.objects.create_user("plain", password="Pl@in!Pass12")

    def _start_reset(self, username):
        return self.client.post(reverse("forgot_password"), {"username": username})

    def _wrong_answer_response(self, username):
        self._start_reset(username)
        return self.client.post(reverse("reset_password"), {"security_answer": "wrong"})

    def test_unknown_user_follows_same_path_as_real_user(self):
        for username in ("victim", "no_such_user"):
            response = self._start_reset(username)
            self.assertRedirects(
                response, reverse("reset_password"), fetch_redirect_response=False
            )

    def test_unknown_user_and_user_without_profile_look_like_real_user(self):
        real = self._wrong_answer_response("victim")
        for username in ("no_such_user", "plain"):
            fake = self._wrong_answer_response(username)
            self.assertEqual(fake.status_code, real.status_code)
            self.assertContains(fake, ResetPasswordView.GENERIC_ERROR)
        self.assertContains(real, ResetPasswordView.GENERIC_ERROR)

    def test_fake_question_is_stable_for_same_username(self):
        self._start_reset("ghost")
        first = self.client.get(reverse("reset_password")).context["question"]
        second = self.client.get(reverse("reset_password")).context["question"]
        self.assertEqual(first, second)

    def test_unknown_user_can_never_be_verified(self):
        self._start_reset("ghost")
        response = self.client.post(
            reverse("reset_password"), {"security_answer": "anything"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("reset_verified", self.client.session)

    def test_verification_of_one_account_cannot_reset_another(self):
        # مهاجم اکانت خودش رو تایید می‌کنه
        self._start_reset("attacker")
        self.client.post(reverse("reset_password"), {"security_answer": "mine"})
        self.assertEqual(self.client.session.get("reset_verified"), self.attacker.id)

        # بعد بازیابی قربانی رو شروع می‌کنه: وضعیت قبلی باید پاک بشه
        self._start_reset("victim")
        self.assertNotIn("reset_verified", self.client.session)

        response = self.client.post(
            reverse("set_new_password"),
            {"password1": self.NEW_PASSWORD, "password2": self.NEW_PASSWORD},
        )
        self.assertRedirects(
            response, reverse("forgot_password"), fetch_redirect_response=False
        )
        self.victim.refresh_from_db()
        self.assertTrue(self.victim.check_password("Old!Passw0rd1"))

    def test_mismatched_verification_in_session_is_rejected(self):
        session = self.client.session
        session["reset_user_id"] = self.victim.id
        session["reset_verified"] = self.attacker.id
        session.save()

        response = self.client.get(reverse("set_new_password"))
        self.assertRedirects(
            response, reverse("forgot_password"), fetch_redirect_response=False
        )

    def test_full_flow_changes_password_and_clears_session(self):
        self._start_reset("victim")
        self.client.post(reverse("reset_password"), {"security_answer": " SECRET "})
        response = self.client.post(
            reverse("set_new_password"),
            {"password1": self.NEW_PASSWORD, "password2": self.NEW_PASSWORD},
        )
        self.assertRedirects(
            response, reverse("task_list"), fetch_redirect_response=False
        )

        self.victim.refresh_from_db()
        self.assertTrue(self.victim.check_password(self.NEW_PASSWORD))
        for key in ("reset_user_id", "reset_fake_username", "reset_verified"):
            self.assertNotIn(key, self.client.session)
