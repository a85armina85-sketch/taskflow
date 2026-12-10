from django import template
import jdatetime

register = template.Library()

PERSIAN_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")


@register.filter
def to_persian(value):
    """تبدیل ارقام لاتین به فارسی."""
    return str(value).translate(PERSIAN_DIGITS)


@register.filter
def to_jalali(value, fmt="%Y/%m/%d"):
    """تبدیل تاریخ میلادی به شمسی."""
    if not value:
        return ""
    try:
        jalali = jdatetime.date.fromgregorian(date=value)
        return jalali.strftime(fmt)
    except Exception:
        return ""
