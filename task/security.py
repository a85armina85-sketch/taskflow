import hashlib
import hmac
import re
import unicodedata
from functools import lru_cache

from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password

# حروف عربی -> فارسی
_CHAR_MAP = str.maketrans(
    {
        "ي": "ی",
        "ى": "ی",
        "ك": "ک",
    }
)

# ارقام فارسی و عربی -> انگلیسی
_DIGIT_MAP = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "0123456789" * 2)


def normalize_answer(value):
    """جواب سؤال امنیتی رو برای مقایسه یکدست می‌کنه."""
    text = unicodedata.normalize("NFKC", value or "")
    text = text.translate(_CHAR_MAP).translate(_DIGIT_MAP).casefold()
    # حذف همه‌ی فاصله‌ها، نیم‌فاصله و ZWJ
    return re.sub(r"[\s\u200c\u200d]+", "", text)


@lru_cache(maxsize=1)
def _dummy_hash():
    return make_password("taskflow-dummy-answer")


def burn_answer_check(raw_answer):
    """
    برای نام کاربری‌های ناموجود یک بررسی هش الکی انجام می‌دهد تا زمان پاسخ
    با کاربر واقعی یکسان باشد و از روی تفاوت زمان، وجود کاربر لو نرود.
    """
    check_password(normalize_answer(raw_answer), _dummy_hash())


def fake_question_key(username, choices):
    """
    برای نام کاربری ناموجود یک سؤال ثابت (به ازای هر نام) انتخاب می‌کند تا
    با هر بار تلاش عوض نشود. choices همان SECURITY_QUESTIONS است.
    """
    digest = hmac.new(
        settings.SECRET_KEY.encode(),
        username.casefold().encode(),
        hashlib.sha256,
    ).digest()
    return choices[digest[0] % len(choices)][0]
