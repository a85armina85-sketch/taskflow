import json

from django.contrib.auth.models import User
from django.test import TestCase

from .models import Task


class TaskStatusLogicTests(TestCase):
    """
    رفتار فعلی منطق status/progress/completed را قفل می‌کند تا ریفکتور
    آن را بی‌صدا عوض نکند. فقط رفتارهای درست و مورد انتظار پوشش داده می‌شوند.
    """

    def setUp(self):
        self.user = User.objects.create_user(
            username="status-user", password="test-pass"
        )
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
        return response

    # ---------- ساخت ----------
    def test_create_defaults_to_todo(self):
        task = self._create()
        self.assertEqual(self._state(task), ("todo", 0, False))

    def test_create_with_progress_becomes_doing(self):
        task = self._create(progress=50)
        self.assertEqual(self._state(task), ("doing", 50, False))
        self.assertEqual(task.last_manual_progress, 50)

    def test_create_with_done_status_completes_task(self):
        task = self._create(status="done")
        self.assertEqual(self._state(task), ("done", 100, True))

    def test_create_with_full_progress_completes_task(self):
        task = self._create(progress=100)
        self.assertEqual(self._state(task), ("done", 100, True))

    # ---------- toggle (POST) ----------
    def test_toggle_complete_then_restore_previous_progress(self):
        task = self._task(status="doing", progress=40)
        url = f"/api/tasks/{task.pk}/toggle/"

        response = self._send("post", url, {"completed": True})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {"ok": True, "completed": True, "progress": 100, "status": "done"},
        )
        self.assertEqual(self._state(task), ("done", 100, True))

        response = self._send("post", url, {"completed": False})
        self.assertEqual(
            response.json(),
            {"ok": True, "completed": False, "progress": 40, "status": "doing"},
        )
        self.assertEqual(self._state(task), ("doing", 40, False))

    def test_toggle_zero_progress_task_roundtrip(self):
        task = self._task()
        url = f"/api/tasks/{task.pk}/toggle/"

        self._send("post", url, {"completed": True})
        self.assertEqual(self._state(task), ("done", 100, True))

        self._send("post", url, {"completed": False})
        self.assertEqual(self._state(task), ("todo", 0, False))

    # ---------- toggle (PATCH) ----------
    def test_toggle_patch_full_progress_completes_task(self):
        task = self._task()
        response = self._send(
            "patch", f"/api/tasks/{task.pk}/toggle/", {"progress": 100}
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self._state(task), ("done", 100, True))

    def test_toggle_patch_lower_progress_reopens_completed_task(self):
        task = self._task(status="done", progress=100, completed=True)
        response = self._send(
            "patch", f"/api/tasks/{task.pk}/toggle/", {"progress": 30}
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self._state(task), ("doing", 30, False))

    # ---------- ویرایش ----------
    def test_update_status_done_completes_task(self):
        task = self._task()
        self._update(task, {"status": "done"})
        self.assertEqual(self._state(task), ("done", 100, True))

    def test_update_status_todo_resets_progress(self):
        task = self._task(status="doing", progress=40, last_manual_progress=40)
        self._update(task, {"status": "todo"})
        self.assertEqual(self._state(task), ("todo", 0, False))
        self.assertEqual(task.last_manual_progress, 0)

    def test_update_status_doing_on_fresh_task_starts_at_ten_percent(self):
        task = self._task()
        self._update(task, {"status": "doing"})
        self.assertEqual(self._state(task), ("doing", 10, False))
        self.assertEqual(task.last_manual_progress, 10)

    def test_update_full_progress_completes_task(self):
        task = self._task(status="doing", progress=50)
        self._update(task, {"progress": 100})
        self.assertEqual(self._state(task), ("done", 100, True))

    def test_update_lower_progress_reopens_completed_task(self):
        task = self._task(status="done", progress=100, completed=True)
        self._update(task, {"progress": 60})
        self.assertEqual(self._state(task), ("doing", 60, False))
        self.assertEqual(task.last_manual_progress, 60)

    def test_update_zero_progress_reopens_completed_task_as_todo(self):
        task = self._task(status="done", progress=100, completed=True)
        self._update(task, {"progress": 0})
        self.assertEqual(self._state(task), ("todo", 0, False))

    def test_update_title_only_keeps_state(self):
        task = self._task(status="doing", progress=50)
        self._update(task, {"title": "عنوان جدید"})
        self.assertEqual(self._state(task), ("doing", 50, False))
        self.assertEqual(task.title, "عنوان جدید")
