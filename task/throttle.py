import hashlib
import time

from django.conf import settings
from django.core.cache import cache


def get_client_ip(request):
    """
    آی‌پی کلاینت. پشت پروکسی (nginx) باید NUM_PROXIES را در settings
    برابر تعداد پروکسی‌های مورد اعتماد بگذاری؛ در غیر این صورت هدر
    X-Forwarded-For نادیده گرفته می‌شود چون جعل‌پذیر است.
    """
    num_proxies = getattr(settings, "NUM_PROXIES", 0)
    if num_proxies:
        forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
        parts = [part.strip() for part in forwarded.split(",") if part.strip()]
        if len(parts) >= num_proxies:
            return parts[-num_proxies]
    return request.META.get("REMOTE_ADDR", "unknown")


class Throttle:
    """
    محدودیت تعداد تلاش با پنجره‌ی زمانی ثابت.
    شمارنده با اولین تلاش شروع می‌شود و بعد از window ثانیه خودکار پاک می‌شود.
    """

    def __init__(self, scope, limit, window):
        self.scope = scope
        self.limit = limit
        self.window = window

    def _key(self, identifier):
        digest = hashlib.sha256(str(identifier).casefold().encode()).hexdigest()[:32]
        return f"throttle:{self.scope}:{digest}"

    def _get(self, identifier):
        data = cache.get(self._key(identifier))
        if data and data["reset_at"] > time.time():
            return data
        return None

    def is_blocked(self, identifier):
        data = self._get(identifier)
        return bool(data and data["count"] >= self.limit)

    def retry_after(self, identifier):
        """چند ثانیه تا آزاد شدن مانده (۰ اگر مسدود نیست)."""
        data = self._get(identifier)
        if data and data["count"] >= self.limit:
            return max(1, int(data["reset_at"] - time.time()))
        return 0

    def hit(self, identifier):
        """یک تلاش (معمولاً ناموفق) ثبت می‌کند و تعداد فعلی را برمی‌گرداند."""
        now = time.time()
        data = self._get(identifier) or {"count": 0, "reset_at": now + self.window}
        data["count"] += 1
        cache.set(
            self._key(identifier),
            data,
            timeout=max(1, int(data["reset_at"] - now)),
        )
        return data["count"]

    def reset(self, identifier):
        cache.delete(self._key(identifier))


# ---------------------------------------------------------------
# محدودیت‌های بازیابی رمز
# ---------------------------------------------------------------
FIFTEEN_MINUTES = 15 * 60

# شروع بازیابی (وارد کردن نام کاربری): به ازای هر آی‌پی
RESET_START_IP = Throttle("reset-start-ip", limit=15, window=FIFTEEN_MINUTES)

# جواب اشتباه به سؤال امنیتی: به ازای هر نام کاربری (چه واقعی چه ناموجود،
# تا رفتار یکسان بماند) و به ازای هر آی‌پی
RESET_ANSWER_USER = Throttle("reset-answer-user", limit=5, window=FIFTEEN_MINUTES)
RESET_ANSWER_IP = Throttle("reset-answer-ip", limit=20, window=FIFTEEN_MINUTES)


# ---------------------------------------------------------------
# محدودیت‌های لاگین
# ---------------------------------------------------------------
LOGIN_USER = Throttle("login-user", limit=10, window=FIFTEEN_MINUTES)
LOGIN_IP = Throttle("login-ip", limit=30, window=FIFTEEN_MINUTES)
