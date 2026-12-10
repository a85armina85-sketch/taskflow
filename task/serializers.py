from rest_framework import serializers
import jdatetime

from .models import Task, Tag


class TagSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tag
        fields = ["id", "name", "color", "created_at"]
        read_only_fields = ["id", "created_at"]


class TaskSerializer(serializers.ModelSerializer):
    priority_display = serializers.CharField(
        source="get_priority_display", read_only=True
    )
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    due_date_display = serializers.SerializerMethodField()
    due_date_status = serializers.SerializerMethodField()
    progress = serializers.IntegerField(min_value=0, max_value=100, required=False)
    tags = TagSerializer(many=True, read_only=True)
    tag_ids = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=Tag.objects.none(),
        write_only=True,
        required=False,
        source="tags",
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get("request")
        if request and request.user.is_authenticated:
            self.fields["tag_ids"].queryset = Tag.objects.filter(user=request.user)

    class Meta:
        model = Task
        fields = [
            "id",
            "title",
            "description",
            "priority",
            "priority_display",
            "status",
            "status_display",
            "progress",
            "last_manual_progress",
            "due_date",
            "due_date_display",
            "due_date_status",
            "completed",
            "tags",
            "tag_ids",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "created_at",
            "updated_at",
            "last_manual_progress",
            "due_date_display",
            "due_date_status",
        ]

    def get_due_date_display(self, obj):
        """تاریخ شمسی به صورت ۱۴۰۵/۰۷/۱۸"""
        if not obj.due_date:
            return None
        try:
            jalali = jdatetime.date.fromgregorian(date=obj.due_date)
            return jalali.strftime("%Y/%m/%d")
        except Exception:
            return None

    def get_due_date_status(self, obj):
        """وضعیت: overdue | today | tomorrow | soon | future | None"""
        if not obj.due_date or obj.completed:
            return None

        try:
            today = jdatetime.date.today().togregorian()
        except Exception:
            from datetime import date as _date

            today = _date.today()

        delta = (obj.due_date - today).days

        if delta < 0:
            return "overdue"
        elif delta == 0:
            return "today"
        elif delta == 1:
            return "tomorrow"
        elif delta <= 3:
            return "soon"
        else:
            return "future"
