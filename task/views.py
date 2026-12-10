from django.db.models import Count, Q
from django.views.generic import ListView
from django.views import View
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth import login
from django.contrib.auth.views import LoginView
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from datetime import date, timedelta
import re
import jdatetime

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated

from .models import Task, UserProfile, Tag
from .serializers import TaskSerializer, TagSerializer
from .forms import RegisterForm
from .security import burn_answer_check, fake_question_key
from .throttle import (
    LOGIN_IP,
    LOGIN_USER,
    RESET_ANSWER_IP,
    RESET_ANSWER_USER,
    RESET_START_IP,
    get_client_ip,
)


# ═══════════════════════════════════════════════════
#  داشبورد
# ═══════════════════════════════════════════════════
class TaskListView(LoginRequiredMixin, ListView):
    model = Task
    template_name = "task_list.html"
    context_object_name = "tasks"
    ordering = ["-created_at"]

    def get_queryset(self):
        return Task.objects.filter(user=self.request.user).prefetch_related("tags")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        user_tasks = Task.objects.filter(user=self.request.user)
        user_tags = Tag.objects.filter(user=self.request.user)

        stats = user_tasks.aggregate(
            total_count=Count("id"),
            completed_count=Count("id", filter=Q(completed=True)),
            high_priority_count=Count("id", filter=Q(priority="high", completed=False)),
        )

        total = stats["total_count"]
        completed = stats["completed_count"]
        remaining = total - completed
        progress = int((completed / total) * 100) if total else 0

        today_jalali = jdatetime.date.today()
        today = today_jalali.togregorian()
        tomorrow = today + timedelta(days=1)
        soon_limit = today + timedelta(days=3)
        current_week_start = today - timedelta(days=today_jalali.weekday())

        week_value = self.request.GET.get("week", "")
        try:
            week_anchor = date.fromisoformat(week_value) if week_value else today
            week_anchor_jalali = jdatetime.date.fromgregorian(date=week_anchor)
            week_start_jalali = week_anchor_jalali - timedelta(
                days=week_anchor_jalali.weekday()
            )
            week_start = week_start_jalali.togregorian()
            if week_start < date.min + timedelta(
                days=7
            ) or week_start > date.max - timedelta(days=7):
                raise ValueError("Week is outside the supported date range")
        except (OverflowError, TypeError, ValueError):
            week_start = current_week_start
            week_start_jalali = jdatetime.date.fromgregorian(date=week_start)
        week_end = week_start + timedelta(days=6)
        weekly_tasks_by_date = {}
        for task in (
            user_tasks.filter(due_date__gte=week_start, due_date__lte=week_end)
            .order_by("due_date", "-priority", "created_at")
            .prefetch_related("tags")
        ):
            weekly_tasks_by_date.setdefault(task.due_date, []).append(task)

        weekday_names = [
            "شنبه",
            "یکشنبه",
            "دوشنبه",
            "سه‌شنبه",
            "چهارشنبه",
            "پنجشنبه",
            "جمعه",
        ]
        month_names = [
            "فروردین",
            "اردیبهشت",
            "خرداد",
            "تیر",
            "مرداد",
            "شهریور",
            "مهر",
            "آبان",
            "آذر",
            "دی",
            "بهمن",
            "اسفند",
        ]
        persian_digits = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
        weekly_days = []
        for day_offset, weekday_name in enumerate(weekday_names):
            day_date = week_start + timedelta(days=day_offset)
            jalali_day = jdatetime.date.fromgregorian(date=day_date)
            day_tasks = weekly_tasks_by_date.get(day_date, [])
            completed_count = sum(task.completed for task in day_tasks)
            weekly_days.append(
                {
                    "weekday": weekday_name,
                    "date": day_date,
                    "date_display": (
                        f"{str(jalali_day.day).translate(persian_digits)} "
                        f"{month_names[jalali_day.month - 1]}"
                    ),
                    "is_today": day_date == today,
                    "tasks": day_tasks,
                    "task_count": len(day_tasks),
                    "completed_count": completed_count,
                    "progress": int(completed_count * 100 / len(day_tasks))
                    if day_tasks
                    else 0,
                }
            )

        week_start_jalali = jdatetime.date.fromgregorian(date=week_start)
        week_end_jalali = jdatetime.date.fromgregorian(date=week_end)
        start_day = str(week_start_jalali.day).translate(persian_digits)
        end_day = str(week_end_jalali.day).translate(persian_digits)
        if week_start_jalali.year == week_end_jalali.year:
            if week_start_jalali.month == week_end_jalali.month:
                week_label = (
                    f"{start_day} تا {end_day} "
                    f"{month_names[week_end_jalali.month - 1]} "
                    f"{str(week_end_jalali.year).translate(persian_digits)}"
                )
            else:
                week_label = (
                    f"{start_day} {month_names[week_start_jalali.month - 1]} تا "
                    f"{end_day} {month_names[week_end_jalali.month - 1]} "
                    f"{str(week_end_jalali.year).translate(persian_digits)}"
                )
        else:
            week_label = (
                f"{start_day} {month_names[week_start_jalali.month - 1]} "
                f"{str(week_start_jalali.year).translate(persian_digits)} تا "
                f"{end_day} {month_names[week_end_jalali.month - 1]} "
                f"{str(week_end_jalali.year).translate(persian_digits)}"
            )
        overdue_tasks = list(
            user_tasks.filter(due_date__lt=today, completed=False)
            .order_by("due_date", "-priority", "created_at")
            .prefetch_related("tags")
        )

        calendar_month = self.request.GET.get("calendar", "")
        try:
            year, month = (int(part) for part in calendar_month.split("-"))
            calendar_first = jdatetime.date(year, month, 1)
        except (TypeError, ValueError):
            calendar_first = jdatetime.date(today_jalali.year, today_jalali.month, 1)

        next_month_first = (
            jdatetime.date(calendar_first.year + 1, 1, 1)
            if calendar_first.month == 12
            else jdatetime.date(calendar_first.year, calendar_first.month + 1, 1)
        )
        previous_month_last = calendar_first.togregorian() - timedelta(days=1)
        next_month_first_gregorian = next_month_first.togregorian()
        days_in_month = (next_month_first_gregorian - calendar_first.togregorian()).days

        tasks_by_date = {}
        for task in user_tasks.filter(
            due_date__gte=calendar_first.togregorian(),
            due_date__lt=next_month_first_gregorian,
        ).only("title", "due_date"):
            task_date = task.due_date.isoformat()
            tasks_by_date.setdefault(task_date, []).append(task.title)

        calendar_days = [None] * calendar_first.weekday()
        for day_number in range(1, days_in_month + 1):
            jalali_day = jdatetime.date(
                calendar_first.year, calendar_first.month, day_number
            )
            gregorian_date = jalali_day.togregorian()
            date_key = gregorian_date.isoformat()
            day_tasks = tasks_by_date.get(date_key, [])
            calendar_days.append(
                {
                    "number": str(day_number).translate(persian_digits),
                    "date": date_key,
                    "is_today": jalali_day == today_jalali,
                    "task_count": len(day_tasks),
                    "task_count_display": str(len(day_tasks)).translate(persian_digits),
                    "task_titles": day_tasks,
                }
            )

        calendar_selected_date = (
            today.isoformat()
            if (calendar_first.year, calendar_first.month)
            == (today_jalali.year, today_jalali.month)
            else calendar_first.togregorian().isoformat()
        )
        previous_month = jdatetime.date.fromgregorian(date=previous_month_last)
        previous_month_value = f"{previous_month.year:04d}-{previous_month.month:02d}"
        next_month_value = f"{next_month_first.year:04d}-{next_month_first.month:02d}"

        context.update(
            {
                "total": total,
                "completed": completed,
                "remaining": remaining,
                "high_priority": stats["high_priority_count"],
                "progress": progress,
                "today": today,
                "tomorrow": tomorrow,
                "soon_limit": soon_limit,
                "user_tags": user_tags,
                "weekly_days": weekly_days,
                "week_label": week_label,
                "week_start": week_start,
                "week_today_value": current_week_start.isoformat(),
                "week_previous_value": (week_start - timedelta(days=7)).isoformat(),
                "week_next_value": (week_start + timedelta(days=7)).isoformat(),
                "week_task_count": sum(day["task_count"] for day in weekly_days),
                "week_completed_count": sum(
                    day["completed_count"] for day in weekly_days
                ),
                "overdue_tasks": overdue_tasks,
                "calendar_days": calendar_days,
                "calendar_month_label": (
                    f"{month_names[calendar_first.month - 1]} "
                    f"{str(calendar_first.year).translate(persian_digits)}"
                ),
                "calendar_prev_url": f"?calendar={previous_month_value}#calendar",
                "calendar_next_url": f"?calendar={next_month_value}#calendar",
                "calendar_selected_date": calendar_selected_date,
                "calendar_selected_tasks": tasks_by_date.get(
                    calendar_selected_date, []
                ),
            }
        )
        return context


# ═══════════════════════════════════════════════════
#  ثبت‌نام
# ═══════════════════════════════════════════════════
class RegisterView(View):
    """صفحه ثبت‌نام کاربر جدید."""

    def get(self, request):
        if request.user.is_authenticated:
            return redirect("task_list")

        form = RegisterForm()
        return render(request, "register.html", {"form": form})

    def post(self, request):
        form = RegisterForm(request.POST)

        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect("task_list")

        return render(request, "register.html", {"form": form})


# ═══════════════════════════════════════════════════
#  ورود (با محدودیت تعداد تلاش)
# ═══════════════════════════════════════════════════
class ThrottledLoginView(LoginView):
    """LoginView استاندارد + محدودیت تلاش ناموفق به ازای نام کاربری و آی‌پی."""

    template_name = "login.html"

    @staticmethod
    def _identity(request):
        ip = get_client_ip(request)
        username = request.POST.get("username", "").strip()[:150]
        return ip, username

    def post(self, request, *args, **kwargs):
        ip, username = self._identity(request)

        # وقتی مسدود است رمز (حتی درست) اصلاً بررسی نمی‌شود
        if LOGIN_IP.is_blocked(ip) or LOGIN_USER.is_blocked(username):
            message = _blocked_message(
                LOGIN_IP.retry_after(ip),
                LOGIN_USER.retry_after(username),
            )
            # فرم بدون داده (unbound) تا authenticate اجرا نشود
            form = self.get_form_class()(request=request)
            return self.render_to_response(
                self.get_context_data(form=form, throttle_error=message),
                status=429,
            )

        return super().post(request, *args, **kwargs)

    def form_invalid(self, form):
        ip, username = self._identity(self.request)
        LOGIN_IP.hit(ip)
        if username:
            LOGIN_USER.hit(username)
        return super().form_invalid(form)

    def form_valid(self, form):
        _, username = self._identity(self.request)
        if username:
            LOGIN_USER.reset(username)
        return super().form_valid(form)


# ═══════════════════════════════════════════════════
#  بازیابی رمز — ابزارهای مشترک
# ═══════════════════════════════════════════════════
RESET_SESSION_KEYS = ("reset_user_id", "reset_fake_username", "reset_verified")


def _clear_reset_session(request):
    """همه‌ی کلیدهای بازیابی رمز رو پاک می‌کنه (قبل از هر بازیابی جدید)."""
    for key in RESET_SESSION_KEYS:
        request.session.pop(key, None)


def _blocked_message(*retry_seconds):
    """پیام مسدودی با زمان باقی‌مانده (به دقیقه، رو به بالا)."""
    wait = max(retry_seconds)
    minutes = max(1, -(-wait // 60))
    return f"تلاش‌های ناموفق زیاد بود. حدود {minutes} دقیقه دیگر دوباره امتحان کن."


# ═══════════════════════════════════════════════════
#  فراموشی رمز — مرحله ۱
# ═══════════════════════════════════════════════════
class ForgotPasswordView(View):
    """صفحه وارد کردن نام کاربری برای بازیابی رمز."""

    def get(self, request):
        if request.user.is_authenticated:
            return redirect("task_list")
        _clear_reset_session(request)
        return render(request, "forgot_password.html")

    def post(self, request):
        if request.user.is_authenticated:
            return redirect("task_list")

        # هر بازیابی جدید از صفر شروع می‌شود
        _clear_reset_session(request)

        ip = get_client_ip(request)
        if RESET_START_IP.is_blocked(ip):
            return render(
                request,
                "forgot_password.html",
                {"error": _blocked_message(RESET_START_IP.retry_after(ip))},
                status=429,
            )
        RESET_START_IP.hit(ip)

        username = request.POST.get("username", "").strip()[:150]
        if not username:
            return render(
                request,
                "forgot_password.html",
                {"error": "نام کاربری را وارد کن."},
            )

        user = User.objects.filter(username=username).select_related("profile").first()

        if user is not None and hasattr(user, "profile"):
            request.session["reset_user_id"] = user.id
        else:
            # کاربر ناموجود (یا بدون سؤال امنیتی) دقیقاً همان مسیر را می‌رود
            # تا وجود یا نبودن نام کاربری مشخص نشود.
            request.session["reset_fake_username"] = username

        return redirect("reset_password")


# ═══════════════════════════════════════════════════
#  بازیابی رمز — مرحله ۲
# ═══════════════════════════════════════════════════
class ResetPasswordView(View):
    """صفحه نمایش سؤال امنیتی و چک کردن جواب."""

    GENERIC_ERROR = "جواب اشتباهه. دوباره تلاش کن."

    def _get_target(self, request):
        """(user, fake_username) برمی‌گرداند؛ اگر چیزی نبود (None, None)."""
        user_id = request.session.get("reset_user_id")
        if user_id:
            user = User.objects.filter(id=user_id).select_related("profile").first()
            if user is not None and hasattr(user, "profile"):
                return user, None
            return None, None

        fake_username = request.session.get("reset_fake_username")
        if fake_username:
            return None, fake_username

        return None, None

    def _render_question(self, request, user, fake_username, error=None, status=200):
        if user is not None:
            username = user.username
            question = user.profile.get_security_question_display()
        else:
            username = fake_username
            key = fake_question_key(fake_username, UserProfile.SECURITY_QUESTIONS)
            question = dict(UserProfile.SECURITY_QUESTIONS)[key]

        context = {"username": username, "question": question}
        if error:
            context["error"] = error
        return render(request, "reset_password.html", context, status=status)

    def get(self, request):
        user, fake_username = self._get_target(request)

        if user is None and fake_username is None:
            _clear_reset_session(request)
            return redirect("forgot_password")

        return self._render_question(request, user, fake_username)

    def post(self, request):
        user, fake_username = self._get_target(request)

        if user is None and fake_username is None:
            _clear_reset_session(request)
            return redirect("forgot_password")

        # برای کاربر واقعی و ناموجود دقیقاً یک جور شمارش می‌شود
        name = user.username if user is not None else fake_username
        ip = get_client_ip(request)

        # وقتی مسدود است جواب (حتی درست) اصلاً بررسی نمی‌شود
        if RESET_ANSWER_USER.is_blocked(name) or RESET_ANSWER_IP.is_blocked(ip):
            message = _blocked_message(
                RESET_ANSWER_USER.retry_after(name),
                RESET_ANSWER_IP.retry_after(ip),
            )
            return self._render_question(
                request, user, fake_username, error=message, status=429
            )

        answer = request.POST.get("security_answer", "")

        if user is not None:
            is_correct = user.profile.check_security_answer(answer)
        else:
            # هش الکی تا زمان پاسخ با کاربر واقعی تقریباً یکی باشد
            burn_answer_check(answer)
            is_correct = False

        if not is_correct:
            RESET_ANSWER_USER.hit(name)
            RESET_ANSWER_IP.hit(ip)
            return self._render_question(
                request, user, fake_username, error=self.GENERIC_ERROR
            )

        RESET_ANSWER_USER.reset(name)

        # تأیید به همین کاربر وصل است (نه یک True عمومی)
        request.session["reset_verified"] = user.id
        return redirect("set_new_password")


# ═══════════════════════════════════════════════════
#  بازیابی رمز — مرحله ۳
# ═══════════════════════════════════════════════════
class SetNewPasswordView(View):
    """صفحه تعیین رمز عبور جدید."""

    def _check_access(self, request):
        user_id = request.session.get("reset_user_id")
        verified = request.session.get("reset_verified")

        # تأیید فقط وقتی معتبره که برای همین کاربر انجام شده باشه
        if not user_id or verified != user_id:
            return None

        return User.objects.filter(id=user_id).first()

    def get(self, request):
        user = self._check_access(request)
        if not user:
            return redirect("forgot_password")

        return render(
            request,
            "set_new_password.html",
            {
                "username": user.username,
            },
        )

    def post(self, request):
        user = self._check_access(request)
        if not user:
            return redirect("forgot_password")

        password1 = request.POST.get("password1", "")
        password2 = request.POST.get("password2", "")

        if password1 != password2:
            return render(
                request,
                "set_new_password.html",
                {
                    "username": user.username,
                    "error": "دو رمز یکسان نیستند.",
                },
            )

        try:
            validate_password(password1, user)
        except ValidationError as e:
            return render(
                request,
                "set_new_password.html",
                {
                    "username": user.username,
                    "error": e.messages[0],
                },
            )

        user.set_password(password1)
        user.save()

        _clear_reset_session(request)

        login(request, user)
        return redirect("task_list")


# ═══════════════════════════════════════════════════
#  API: toggle وضعیت تسک
# ═══════════════════════════════════════════════════
class TaskToggleAPIView(APIView):
    """API برای toggle کردن وضعیت یک تسک."""

    permission_classes = [IsAuthenticated]

    def get_object(self, pk):
        return get_object_or_404(Task, pk=pk, user=self.request.user)

    def patch(self, request, pk):
        task = self.get_object(pk)
        was_completed = task.completed
        serializer = TaskSerializer(
            task, data=request.data, partial=True, context={"request": request}
        )

        if serializer.is_valid():
            task = serializer.save()

            only_completed_sent = (
                "completed" in request.data
                and "progress" not in request.data
                and "status" not in request.data
            )
            if only_completed_sent:
                task.apply_completed_flag_change(was_completed)
            else:
                task.sync_completion()

            task.save(
                update_fields=[
                    "completed",
                    "status",
                    "progress",
                    "last_manual_progress",
                    "updated_at",
                ]
            )
            serializer = TaskSerializer(task, context={"request": request})
            return Response(serializer.data, status=status.HTTP_200_OK)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def post(self, request, pk):
        task = self.get_object(pk)
        task.set_completed(request.data.get("completed", False))
        task.save(
            update_fields=[
                "completed",
                "progress",
                "status",
                "last_manual_progress",
                "updated_at",
            ]
        )

        return Response(
            {
                "ok": True,
                "completed": task.completed,
                "progress": task.progress,
                "status": task.status,
            },
            status=status.HTTP_200_OK,
        )


# ═══════════════════════════════════════════════════
#  API: ساخت تسک
# ═══════════════════════════════════════════════════
class TaskCreateAPIView(APIView):
    """API برای ساخت تسک جدید."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = TaskSerializer(data=request.data, context={"request": request})

        if serializer.is_valid():
            task = serializer.save(user=request.user)
            task.apply_creation_rules()
            task.save()

            serializer = TaskSerializer(task, context={"request": request})
            return Response(serializer.data, status=status.HTTP_201_CREATED)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


# ═══════════════════════════════════════════════════
#  API: ویرایش تسک
# ═══════════════════════════════════════════════════
class TaskUpdateAPIView(APIView):
    """API برای ویرایش تسک."""

    permission_classes = [IsAuthenticated]

    def get_object(self, pk):
        return get_object_or_404(Task, pk=pk, user=self.request.user)

    def _handle_update(self, request, pk):
        task = self.get_object(pk)
        was_completed = task.completed
        partial = request.method == "PATCH"
        serializer = TaskSerializer(
            task, data=request.data, partial=partial, context={"request": request}
        )

        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        task = serializer.save()

        if "progress" in request.data and task.progress < 100:
            task.last_manual_progress = task.progress

        if "status" in request.data:
            task.apply_status_change()
        elif "completed" in request.data and "progress" not in request.data:
            task.apply_completed_flag_change(was_completed)
        else:
            task.sync_completion()

        task.save()

        serializer = TaskSerializer(task, context={"request": request})
        return Response(serializer.data, status=status.HTTP_200_OK)

    def put(self, request, pk):
        return self._handle_update(request, pk)

    def patch(self, request, pk):
        return self._handle_update(request, pk)


# ═══════════════════════════════════════════════════
#  API: حذف تسک
# ═══════════════════════════════════════════════════
class TaskDeleteAPIView(APIView):
    """API برای حذف تسک."""

    permission_classes = [IsAuthenticated]

    def get_object(self, pk):
        return get_object_or_404(Task, pk=pk, user=self.request.user)

    def delete(self, request, pk):
        task = self.get_object(pk)
        task.delete()
        return Response(
            {"ok": True, "message": "تسک حذف شد"},
            status=status.HTTP_200_OK,
        )


# ═══════════════════════════════════════════════════
#  API: برچسب‌ها
# ═══════════════════════════════════════════════════
class TagListCreateAPIView(APIView):
    """لیست برچسب‌های کاربر + ساخت برچسب جدید."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        tags = Tag.objects.filter(user=request.user)
        serializer = TagSerializer(tags, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def post(self, request):
        name = request.data.get("name", "")
        color = request.data.get("color", "#795cff")
        if not isinstance(name, str) or not isinstance(color, str):
            return Response(
                {"error": "نام و رنگ برچسب باید متن باشند."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        name = name.strip()
        color = color.strip()

        if not name:
            return Response(
                {"error": "نام برچسب الزامی است."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if len(name) > 50:
            return Response(
                {"error": "نام برچسب باید حداکثر ۵۰ نویسه باشد."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not re.fullmatch(r"#[0-9a-fA-F]{6}", color):
            return Response(
                {"error": "رنگ باید یک کد HEX معتبر مثل #795cff باشد."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if Tag.objects.filter(user=request.user, name__iexact=name).exists():
            return Response(
                {"error": "این برچسب قبلاً ساخته شده."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        tag = Tag.objects.create(user=request.user, name=name, color=color)
        serializer = TagSerializer(tag)
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class TagDeleteAPIView(APIView):
    """حذف برچسب."""

    permission_classes = [IsAuthenticated]

    def delete(self, request, pk):
        tag = get_object_or_404(Tag, pk=pk, user=request.user)
        tag.delete()
        return Response({"ok": True}, status=status.HTTP_200_OK)
