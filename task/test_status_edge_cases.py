import json

from django.contrib.auth.models import User
from django.test import TestCase

from .models import Task


class TaskStatusEdgeCaseTests(TestCase):
    """رفتار درست برای چهار ناهماهنگی شناخته‌شده در منطق وضعیت تسک."""

    def setUp(self):
        self.user = User.objects.create_user(username="edge-user", password="test-pass")
        self.client.force_login(self.user)

    # ---------- کمکی‌ها ----------
    def _task(self, **fields):
        return Task.objects.create(user=self.user, title="وظیفه", **fields)

    def _send(self, method, url, payload):
        return getattr(self.client, method)(
            url, data=json.dumps(payload), content_type="application/json"
        )

    def _state(self, task):
        task.refresh_from_db()
        return (task.status, task.progress, task.completed)

    def _create(self, **payload):
        response = self._send(
            "post", "/api/tasks/create/", {"title": "تازه", **payload}
        )
        self.assertEqual(response.status_code, 201)
        return Task.objects.get(pk=response.json()["id"])

    def _update(self, task, payload):
        response = self._send("patch", f"/api/tasks/{task.pk}/update/", payload)
        self.assertEqual(response.status_code, 200)

    def _toggle(self, task, completed):
        self._send("post", f"/api/tasks/{task.pk}/toggle/", {"completed": completed})

    # ---------- ۱) پیشرفت روی تسک «در انتظار» ----------
    def test_update_progress_on_todo_task_moves_it_to_doing(self):
        task = self._task()
        self._update(task, {"progress": 60})
        self.assertEqual(self._state(task), ("doing", 60, False))

    # ---------- ۲) بازکردن تسک انجام‌شده با وضعیت doing ----------
    def test_reopening_completed_task_as_doing_restores_previous_progress(self):
        task = self._task(status="doing", progress=40, last_manual_progress=40)
        self._toggle(task, True)
        self.assertEqual(self._state(task), ("done", 100, True))

        self._update(task, {"status": "doing"})
        self.assertEqual(self._state(task), ("doing", 40, False))

    # ---------- ۳) completed به‌تنهایی ----------
    def test_update_with_completed_true_alone_completes_task(self):
        task = self._task()
        self._update(task, {"completed": True})
        self.assertEqual(self._state(task), ("done", 100, True))

    def test_create_with_completed_true_completes_task(self):
        task = self._create(completed=True)
        self.assertEqual(self._state(task), ("done", 100, True))

    # ---------- ۴) آخرین درصد دستی هرگز ۱۰۰ نمی‌شود ----------
    def test_unticking_task_created_at_full_progress_returns_to_todo(self):
        task = self._create(progress=100)
        self.assertEqual(self._state(task), ("done", 100, True))

        self._toggle(task, False)
        self.assertEqual(self._state(task), ("todo", 0, False))
