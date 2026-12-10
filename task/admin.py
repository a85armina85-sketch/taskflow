from django.contrib import admin
from .models import Task, Tag, UserProfile


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "user",
        "priority",
        "status",
        "progress",
        "due_date",
        "completed",
        "created_at",
    )
    list_filter = ("completed", "status", "priority", "created_at")
    search_fields = ("title", "description", "user__username")
    list_editable = ("completed", "priority")
    date_hierarchy = "created_at"
    ordering = ("-created_at",)

    fieldsets = (
        (
            "اطلاعات اصلی",
            {"fields": ("user", "title", "description", "priority", "tags")},
        ),
        (
            "وضعیت",
            {
                "fields": (
                    "status",
                    "progress",
                    "last_manual_progress",
                    "completed",
                    "due_date",
                )
            },
        ),
        ("تاریخ‌ها", {"fields": ("created_at", "updated_at")}),
    )

    readonly_fields = ("created_at", "updated_at")

    filter_horizontal = ("tags",)


@admin.register(Tag)
class TagAdmin(admin.ModelAdmin):
    list_display = ("name", "color", "user", "created_at")
    list_filter = ("user", "created_at")
    search_fields = ("name",)
    ordering = ("name",)


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    """جواب سؤال امنیتی هش‌شده است و عمداً از ادمین قابل مشاهده یا ویرایش نیست."""

    list_display = ("user", "security_question")
    search_fields = ("user__username",)

    fields = ("user", "security_question")
    readonly_fields = ("user",)

    def has_add_permission(self, request):
        # پروفایل فقط از مسیر ثبت‌نام ساخته می‌شود تا جواب هش‌شده داشته باشد
        return False
