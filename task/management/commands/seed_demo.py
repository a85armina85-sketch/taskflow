"""ساخت کاربر دمو با چند وظیفه و برچسب نمونه.

مثال:
    python manage.py seed_demo
    python manage.py seed_demo --username demo --password "رمز-دلخواه"

اگر --password داده نشود، یک رمز تصادفی ساخته و فقط یک‌بار چاپ می‌شود.
اجرای دوباره فقط وظایف و برچسب‌های همین کاربر دمو را از نو می‌سازد.
"""

import secrets
from datetime import timedelta

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from task.models import Tag, Task, UserProfile

DEMO_TAGS = [
    ("کاری", "#795cff"),
    ("شخصی", "#22c55e"),
    ("یادگیری", "#f59e0b"),
]

# (عنوان، توضیح، اولویت، وضعیت، درصد پیشرفت، روز تا سررسید، برچسب)
DEMO_TASKS = [
    ("نوشتن README پروژه", "معرفی، ویژگی‌ها و راهنمای اجرا", "high", "doing", 60, 1, "کاری"),
    ("آماده‌سازی دمو برای مشتری", "داده نمونه و اسکرین‌شات", "high", "todo", 0, 2, "کاری"),
    ("مرور تست‌های پرداخت", "بررسی حالت‌های موفق و ناموفق", "medium", "doing", 30, 4, "کاری"),
    ("مطالعه مستندات Django REST Framework", "بخش Viewsets و Routers", "medium", "todo", 0, 5, "یادگیری"),
    ("خرید هدیه تولد", "", "low", "todo", 0, 6, "شخصی"),
    ("تمرین Docker Compose", "اجرای برنامه به‌همراه PostgreSQL", "medium", "done", 100, -1, "یادگیری"),
    ("پشتیبان‌گیری از دیتابیس", "اسکریپت pg_dump هفتگی", "high", "done", 100, -2, "کاری"),
    ("مرتب‌کردن میز کار", "", "low", "done", 100, -3, "شخصی"),
]


class Command(BaseCommand):
    help = "ساخت کاربر دمو به‌همراه وظایف و برچسب‌های نمونه"

    def add_arguments(self, parser):
        parser.add_argument("--username", default="demo")
        parser.add_argument("--password", default="")

    @transaction.atomic
    def handle(self, *args, **options):
        username = options["username"]
        password = options["password"]

        user, created = User.objects.get_or_create(username=username)
        # رمز فقط برای کاربر تازه یا وقتی صریحاً --password داده شده تغییر می‌کند
        set_password = created or bool(password)
        if set_password:
            password = password or secrets.token_urlsafe(9)
            user.set_password(password)
            user.save()

        profile, _ = UserProfile.objects.get_or_create(
            user=user, defaults={"security_question": "city"}
        )
        if created:
            profile.set_security_answer(secrets.token_urlsafe(8))
            profile.save()

        Task.objects.filter(user=user).delete()
        Tag.objects.filter(user=user).delete()

        tags = {
            name: Tag.objects.create(user=user, name=name, color=color)
            for name, color in DEMO_TAGS
        }

        today = timezone.localdate()
        for title, description, priority, status, progress, days, tag in DEMO_TASKS:
            task = Task(
                user=user,
                title=title,
                description=description,
                priority=priority,
                status=status,
                progress=progress,
                due_date=today + timedelta(days=days),
            )
            task.apply_creation_rules()
            task.save()
            task.tags.add(tags[tag])

        self.stdout.write(
            self.style.SUCCESS(
                f"کاربر دمو «{username}» با {len(DEMO_TASKS)} وظیفه آماده است."
            )
        )
        if set_password:
            self.stdout.write(f"رمز عبور: {password}")
        else:
            self.stdout.write("رمز کاربر موجود تغییر نکرد.")
