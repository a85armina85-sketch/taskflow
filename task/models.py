from django.db import models
from django.core.validators import MaxValueValidator, MinValueValidator
from django.contrib.auth.models import User
from django.contrib.auth.hashers import check_password, make_password

from .security import normalize_answer


class Tag(models.Model):
    """برچسب/دسته‌بندی برای وظایف."""

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="tags",
        verbose_name="کاربر",
    )
    name = models.CharField(
        verbose_name="نام برچسب",
        max_length=50,
    )
    color = models.CharField(
        verbose_name="رنگ",
        max_length=7,
        default="#795cff",
        help_text="کد رنگ HEX مثل #795cff",
    )
    created_at = models.DateTimeField(
        verbose_name="تاریخ ایجاد",
        auto_now_add=True,
    )

    class Meta:
        verbose_name = "برچسب"
        verbose_name_plural = "برچسب‌ها"
        ordering = ["name"]
        unique_together = [("user", "name")]

    def __str__(self):
        return self.name


class Task(models.Model):
    PRIORITY_CHOICES = [
        ("low", "پایین"),
        ("medium", "متوسط"),
        ("high", "بالا"),
    ]

    STATUS_CHOICES = [
        ("todo", "در انتظار"),
        ("doing", "در حال انجام"),
        ("done", "انجام‌شده"),
    ]

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="tasks",
        verbose_name="کاربر",
    )
    title = models.CharField(
        verbose_name="عنوان",
        max_length=200,
    )
    description = models.TextField(
        verbose_name="توضیحات",
        blank=True,
    )
    priority = models.CharField(
        verbose_name="اولویت",
        max_length=10,
        choices=PRIORITY_CHOICES,
        default="medium",
    )
    status = models.CharField(
        verbose_name="وضعیت",
        max_length=10,
        choices=STATUS_CHOICES,
        default="todo",
    )
    progress = models.PositiveIntegerField(
        verbose_name="درصد پیشرفت",
        default=0,
        help_text="بین ۰ تا ۱۰۰",
        validators=[MinValueValidator(0), MaxValueValidator(100)],
    )
    last_manual_progress = models.PositiveIntegerField(
        verbose_name="آخرین درصد دستی",
        default=0,
        help_text="آخرین درصدی که کاربر دستی وارد کرده",
        validators=[MinValueValidator(0), MaxValueValidator(100)],
    )
    due_date = models.DateField(
        verbose_name="تاریخ سررسید",
        null=True,
        blank=True,
    )
    completed = models.BooleanField(
        verbose_name="تکمیل شده",
        default=False,
    )
    tags = models.ManyToManyField(
        Tag,
        blank=True,
        related_name="tasks",
        verbose_name="برچسب‌ها",
    )
    created_at = models.DateTimeField(
        verbose_name="تاریخ ایجاد",
        auto_now_add=True,
    )
    updated_at = models.DateTimeField(
        verbose_name="آخرین ویرایش",
        auto_now=True,
    )

    class Meta:
        verbose_name = "وظیفه"
        verbose_name_plural = "وظایف"
        ordering = ["-created_at"]

    def __str__(self):
        return self.title

    # ---------------------------------------------------------------
    # قوانین همگام‌سازی status / progress / completed
    # این متدها فقط فیلدها را در حافظه تغییر می‌دهند؛ ذخیره با caller است.
    # ---------------------------------------------------------------
    def apply_creation_rules(self):
        """بعد از ساخت یک تسک جدید."""
        # «آخرین درصد دستی» هرگز ۱۰۰ نیست، وگرنه برداشتن تیک تسک را روی ۱۰۰٪
        # در حال انجام نگه می‌دارد.
        self.last_manual_progress = self.progress if self.progress < 100 else 0

        if self.completed or self.status == "done" or self.progress == 100:
            self.completed = True
            self.status = "done"
            self.progress = 100
        elif self.progress > 0:
            self.status = "doing"

    def apply_status_change(self):
        """وقتی کاربر هنگام ویرایش، status را صریحاً فرستاده است."""
        if self.status == "done":
            self.completed = True
            self.progress = 100
        elif self.status == "todo":
            self.completed = False
            self.progress = 0
            self.last_manual_progress = 0
        elif self.status == "doing":
            self.completed = False
            if self.progress in (0, 100):
                # پیشرفت قبلی برمی‌گردد؛ اگر نبود از ۱۰٪ شروع می‌شود
                restored = self.last_manual_progress
                self.progress = restored if 0 < restored < 100 else 10
                self.last_manual_progress = self.progress

    def apply_completed_flag_change(self, was_completed):
        """
        وقتی کاربر فقط completed را فرستاده (بدون status و progress)، مثل
        تیک «انجام شد» رفتار می‌کند. was_completed مقدار قبل از ذخیره است.
        """
        if self.completed != was_completed:
            self.set_completed(self.completed)
        else:
            self.sync_completion()

    def sync_completion(self):
        """completed و status را با progress هماهنگ می‌کند. اگر چیزی عوض شد True برمی‌گرداند."""
        if self.progress == 100 and not self.completed:
            self.completed = True
            self.status = "done"
            return True

        if self.progress < 100 and self.completed:
            self.completed = False
            self.status = "doing" if self.progress > 0 else "todo"
            return True

        if not self.completed and self.progress > 0 and self.status == "todo":
            self.status = "doing"
            return True

        return False

    def set_completed(self, completed):
        """تیک «انجام شد» (toggle): پیشرفت قبلی هنگام برداشتن تیک برگردانده می‌شود."""
        if completed:
            if self.progress < 100:
                self.last_manual_progress = self.progress
            self.progress = 100
            self.status = "done"
        else:
            self.progress = self.last_manual_progress or 0
            self.status = "doing" if self.progress > 0 else "todo"

        self.completed = completed


class UserProfile(models.Model):
    """پروفایل کاربر — اطلاعات اضافی مثل سؤال امنیتی."""

    SECURITY_QUESTIONS = [
        ("pet", "نام اولین حیوان خانگی‌ات؟"),
        ("city", "شهر تولدت کجاست؟"),
        ("friend", "اسم بهترین دوست دوران کودکی‌ات؟"),
        ("teacher", "اسم اولین معلمت؟"),
        ("food", "غذای مورد علاقه‌ات؟"),
    ]

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="profile",
        verbose_name="کاربر",
    )
    security_question = models.CharField(
        verbose_name="سؤال امنیتی",
        max_length=20,
        choices=SECURITY_QUESTIONS,
    )
    security_answer = models.CharField(
        verbose_name="جواب سؤال امنیتی",
        max_length=200,
    )

    class Meta:
        verbose_name = "پروفایل کاربر"
        verbose_name_plural = "پروفایل کاربران"

    def __str__(self):
        return f"پروفایل {self.user.username}"

    def set_security_answer(self, raw_answer):
        """جواب رو نرمال و هش می‌کنه (متن ساده هیچ‌وقت ذخیره نمی‌شه)."""
        self.security_answer = make_password(normalize_answer(raw_answer))

    def check_security_answer(self, raw_answer):
        """جواب واردشده رو با نسخه‌ی هش‌شده مقایسه می‌کنه."""
        return check_password(normalize_answer(raw_answer), self.security_answer)
