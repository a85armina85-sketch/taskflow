from io import StringIO

from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase

from .models import Tag, Task


class SeedDemoCommandTests(TestCase):
    def run_command(self, *args):
        out = StringIO()
        call_command("seed_demo", *args, stdout=out)
        return out.getvalue()

    def test_creates_demo_user_with_tasks_and_tags(self):
        self.run_command("--password", "demo-pass-123")
        user = User.objects.get(username="demo")
        self.assertTrue(user.check_password("demo-pass-123"))
        self.assertEqual(Task.objects.filter(user=user).count(), 8)
        self.assertEqual(Tag.objects.filter(user=user).count(), 3)
        self.assertTrue(Task.objects.filter(user=user, status="done", completed=True).exists())

    def test_is_idempotent_and_does_not_touch_other_users(self):
        other = User.objects.create_user("someone", password="x-pass-12345")
        Task.objects.create(user=other, title="مال کاربر دیگر")

        self.run_command("--password", "demo-pass-123")
        self.run_command("--password", "demo-pass-123")

        self.assertEqual(Task.objects.filter(user__username="demo").count(), 8)
        self.assertEqual(Task.objects.filter(user=other).count(), 1)

    def test_generates_password_when_missing(self):
        output = self.run_command()
        user = User.objects.get(username="demo")
        self.assertIn("رمز عبور:", output)
        self.assertTrue(user.has_usable_password())
