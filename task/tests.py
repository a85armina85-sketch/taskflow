from datetime import timedelta
import json

import jdatetime
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.test import TestCase

from .models import Task


class WeeklyPlanViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="weekly-user", password="test-pass")
        self.client.force_login(self.user)

        today_jalali = jdatetime.date.today()
        today = today_jalali.togregorian()
        current_week_start = today - timedelta(days=today_jalali.weekday())
        self.week_start = current_week_start + timedelta(days=7)

        self.incomplete_task = Task.objects.create(
            user=self.user,
            title="کار برنامه‌ریزی‌شده",
            due_date=self.week_start + timedelta(days=1),
            status="doing",
            progress=50,
            priority="high",
        )
        self.completed_task = Task.objects.create(
            user=self.user,
            title="کار انجام‌شده",
            due_date=self.week_start + timedelta(days=2),
            status="done",
            progress=100,
            completed=True,
        )
        self.overdue_task = Task.objects.create(
            user=self.user,
            title="کار عقب‌افتاده",
            due_date=today - timedelta(days=1),
        )
        Task.objects.create(
            user=self.user,
            title="کار عقب‌افتادهٔ تکمیل‌شده",
            due_date=today - timedelta(days=2),
            status="done",
            progress=100,
            completed=True,
        )

        another_user = User.objects.create_user(username="another-user", password="test-pass")
        Task.objects.create(
            user=another_user,
            title="کاربر دیگر",
            due_date=today - timedelta(days=1),
        )

    def test_weekly_plan_shows_tasks_progress_and_only_users_overdue_tasks(self):
        response = self.client.get(
            "/", {"week": (self.week_start + timedelta(days=3)).isoformat()}
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["week_start"], self.week_start)
        self.assertEqual(response.context["week_task_count"], 2)
        self.assertEqual(response.context["week_completed_count"], 1)
        self.assertEqual(
            [task.pk for task in response.context["overdue_tasks"]],
            [self.overdue_task.pk],
        )
        days = response.context["weekly_days"]
        self.assertEqual(len(days), 7)
        self.assertEqual(days[1]["tasks"], [self.incomplete_task])
        self.assertEqual(days[1]["progress"], 0)
        self.assertEqual(days[2]["tasks"], [self.completed_task])
        self.assertEqual(days[2]["progress"], 100)
        self.assertContains(response, "برنامه‌ریزی هفتگی")
        self.assertContains(response, 'data-title="کار برنامه‌ریزی‌شده"')
        previous_week = (self.week_start - timedelta(days=7)).isoformat()
        next_week = (self.week_start + timedelta(days=7)).isoformat()
        self.assertContains(response, f'href="?week={previous_week}#weekly-plan"')
        self.assertContains(response, f'href="?week={next_week}#weekly-plan"')
        self.assertContains(response, "کار عقب‌افتاده")

    def test_invalid_week_date_falls_back_to_current_week(self):
        today_jalali = jdatetime.date.today()
        today = today_jalali.togregorian()
        expected_start = today - timedelta(days=today_jalali.weekday())
        for week_value in ("not-a-date", "0001-01-01", "9999-12-31"):
            with self.subTest(week=week_value):
                response = self.client.get("/", {"week": week_value})
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.context["week_start"], expected_start)

    def test_anonymous_user_is_redirected(self):
        self.client.logout()

        response = self.client.get("/")

        self.assertEqual(response.status_code, 302)

    def test_empty_week_and_overdue_states_render(self):
        Task.objects.filter(user=self.user).delete()

        response = self.client.get("/", {"week": self.week_start.isoformat()})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["week_task_count"], 0)
        self.assertEqual(response.context["overdue_tasks"], [])
        self.assertContains(response, "کاری برای این روز ثبت نشده.")
        self.assertContains(response, "کار عقب‌افتاده‌ای نداری.")


class TaskApiWorkflowTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="api-user", password="test-pass")
        self.client.force_login(self.user)

    def test_create_edit_complete_and_delete_task(self):
        response = self.client.post(
            "/api/tasks/create/",
            data=json.dumps({"title": "کار تازه"}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201)
        task_id = response.json()["id"]

        response = self.client.patch(
            f"/api/tasks/{task_id}/update/",
            data=json.dumps({"title": "کار ویرایش‌شده", "priority": "high"}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["title"], "کار ویرایش‌شده")

        response = self.client.post(
            f"/api/tasks/{task_id}/toggle/",
            data=json.dumps({"completed": True}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["completed"])
        task = Task.objects.get(pk=task_id, user=self.user)
        self.assertEqual(task.status, "done")
        self.assertEqual(task.progress, 100)

        response = self.client.delete(f"/api/tasks/{task_id}/delete/")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Task.objects.filter(pk=task_id).exists())

    def test_task_api_does_not_expose_another_users_tasks(self):
        another_user = User.objects.create_user(username="api-owner", password="test-pass")
        task = Task.objects.create(user=another_user, title="وظیفه خصوصی")

        response = self.client.patch(
            f"/api/tasks/{task.pk}/update/",
            data=json.dumps({"title": "تغییر غیرمجاز"}),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 404)
        task.refresh_from_db()
        self.assertEqual(task.title, "وظیفه خصوصی")

    def test_anonymous_users_are_denied_access_to_task_and_tag_apis(self):
        task = Task.objects.create(user=self.user, title="وظیفه خصوصی")
        tag = self.user.tags.create(name="شخصی")
        self.client.logout()

        api_requests = [
            ("get", "/api/tags/"),
            ("post", "/api/tags/"),
            ("post", "/api/tasks/create/"),
            ("post", f"/api/tasks/{task.pk}/toggle/"),
            ("patch", f"/api/tasks/{task.pk}/toggle/"),
            ("patch", f"/api/tasks/{task.pk}/update/"),
            ("delete", f"/api/tasks/{task.pk}/delete/"),
            ("delete", f"/api/tags/{tag.pk}/delete/"),
        ]

        for method, url in api_requests:
            with self.subTest(method=method, url=url):
                response = getattr(self.client, method)(url)
                self.assertEqual(response.status_code, 403)

    def test_users_cannot_attach_another_users_tag(self):
        another_user = User.objects.create_user(
            username="tag-owner", password="test-password"
        )
        foreign_tag = another_user.tags.create(name="برچسب خصوصی")
        task = Task.objects.create(user=self.user, title="وظیفه من")

        response = self.client.post(
            "/api/tasks/create/",
            data=json.dumps({"title": "وظیفه تازه", "tag_ids": [foreign_tag.pk]}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(Task.objects.filter(user=self.user, title="وظیفه تازه").exists())

        for url in (
            f"/api/tasks/{task.pk}/update/",
            f"/api/tasks/{task.pk}/toggle/",
        ):
            with self.subTest(url=url):
                response = self.client.patch(
                    url,
                    data=json.dumps({"tag_ids": [foreign_tag.pk]}),
                    content_type="application/json",
                )
                self.assertEqual(response.status_code, 400)

        task.refresh_from_db()
        self.assertFalse(task.tags.exists())

    def test_progress_must_be_between_zero_and_one_hundred(self):
        task = Task.objects.create(user=self.user, title="وظیفه من")

        for progress in (0, 100):
            with self.subTest(valid_progress=progress):
                response = self.client.post(
                    "/api/tasks/create/",
                    data=json.dumps(
                        {"title": f"وظیفه با پیشرفت {progress}", "progress": progress}
                    ),
                    content_type="application/json",
                )
                self.assertEqual(response.status_code, 201)

        for progress in (-1, 101):
            with self.subTest(progress=progress):
                response = self.client.post(
                    "/api/tasks/create/",
                    data=json.dumps({"title": "وظیفه تازه", "progress": progress}),
                    content_type="application/json",
                )
                self.assertEqual(response.status_code, 400)

                response = self.client.patch(
                    f"/api/tasks/{task.pk}/update/",
                    data=json.dumps({"progress": progress}),
                    content_type="application/json",
                )
                self.assertEqual(response.status_code, 400)

        for field_name in ("progress", "last_manual_progress"):
            with self.subTest(field=field_name):
                invalid_task = Task(
                    title="وظیفه نامعتبر",
                    **{field_name: 101},
                )
                with self.assertRaises(ValidationError):
                    invalid_task.full_clean()
