# TaskFlow

[![CI](https://github.com/a85armina85-sketch/taskflow/actions/workflows/ci.yml/badge.svg)](https://github.com/a85armina85-sketch/taskflow/actions/workflows/ci.yml)

**TaskFlow** یک مدیریت وظایف فارسی (RTL) با تاریخ شمسی است که با Django، Django REST Framework و PostgreSQL ساخته شده. هر کاربر وظایف، برچسب‌ها و برنامه هفتگی خودش را دارد و داده‌های کاربران کاملاً از هم جدا هستند.

![داشبورد TaskFlow](docs/screenshots/dashboard.png)

<p>
  <img src="docs/screenshots/login.png" alt="صفحه ورود" width="48%">
  <img src="docs/screenshots/mobile.png" alt="نسخه موبایل" width="24%">
</p>

## امکانات

- **داشبورد آماری:** تعداد کل وظایف، انجام‌شده‌ها، باقی‌مانده و وظایف با اولویت بالا، به‌همراه درصد پیشرفت کلی
- **برد کانبان** با سه ستون «در انتظار»، «در حال انجام» و «انجام‌شده»
- **برنامه‌ریزی هفتگی** و **تقویم شمسی** با نمایش وظایف هر روز و کارهای عقب‌افتاده
- **اولویت، تاریخ سررسید، درصد پیشرفت** برای هر وظیفه؛ وضعیت، درصد و تیک «انجام شد» همیشه هماهنگ می‌مانند
- **برچسب‌های رنگی** برای دسته‌بندی وظایف و جستجوی وظایف
- **حالت روشن و تیره** (انتخاب کاربر ذخیره می‌شود)
- **ثبت‌نام، ورود و بازیابی رمز** با سؤال امنیتی (پاسخ به‌صورت هش ذخیره می‌شود) و محدودسازی تعداد تلاش (rate limiting) برای ورود و بازیابی
- **API** برای وظایف و برچسب‌ها (فقط برای کاربر واردشده؛ هر کاربر فقط داده خودش را می‌بیند)
- تنظیمات امنیتی production: HTTPS، کوکی امن، HSTS، `ALLOWED_HOSTS` و `SECRET_KEY` اجباری، بدون SQLite

## تکنولوژی‌ها

Python 3.14 · Django 5.2 · Django REST Framework · PostgreSQL 17 · Gunicorn · WhiteNoise · Docker / Docker Compose · GitHub Actions

## اجرا با Docker (ساده‌ترین راه)

```bash
git clone https://github.com/a85armina85-sketch/taskflow.git
cd taskflow
cp .env.example .env        # سپس DB_PASSWORD را در .env عوض کنید
docker compose up --build
```

برنامه روی `http://localhost:8000` بالا می‌آید. برای داده نمونه و یک کاربر دمو:

```bash
docker compose exec web python manage.py seed_demo
```

رمز کاربر `demo` در خروجی دستور چاپ می‌شود (با `--password` می‌توانید رمز دلخواه بدهید). برای ساخت مدیر سایت:

```bash
docker compose exec web python manage.py createsuperuser
```

## اجرای محلی بدون Docker

به Python 3.14 و یک PostgreSQL در حال اجرا نیاز دارید (SQLite پشتیبانی نمی‌شود).

```bash
python -m venv venv
source venv/bin/activate          # در ویندوز: venv\Scripts\activate
pip install -r requirements.txt

export DJANGO_ENV=development      # در ویندوز PowerShell: $env:DJANGO_ENV = "development"
export DB_NAME=taskflow DB_USER=taskflow DB_PASSWORD=رمز-شما DB_HOST=127.0.0.1 DB_PORT=5432

python manage.py migrate
python manage.py createcachetable
python manage.py seed_demo         # اختیاری
python manage.py runserver
```

نقش و دیتابیس PostgreSQL را یک‌بار بسازید (کاربر باید برای اجرای تست‌ها دسترسی `CREATEDB` داشته باشد):

```sql
CREATE ROLE taskflow LOGIN CREATEDB PASSWORD 'رمز-شما';
CREATE DATABASE taskflow OWNER taskflow;
```

## تست

```bash
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
```

۶۸ تست شامل منطق وضعیت و پیشرفت، جداسازی داده کاربران، امنیت، محدودسازی تلاش‌ها، صفحه‌های خطا و فایل‌های static است. همین تست‌ها با GitHub Actions روی هر push و pull request روی PostgreSQL اجرا می‌شوند (`.github/workflows/ci.yml`).

## API

همه مسیرها نیاز به ورود کاربر دارند.

| متد | مسیر | کار |
|---|---|---|
| POST | `/api/tasks/create/` | ساخت وظیفه |
| PATCH / POST | `/api/tasks/<id>/toggle/` | تیک «انجام شد» |
| PATCH/PUT | `/api/tasks/<id>/update/` | ویرایش وظیفه |
| DELETE | `/api/tasks/<id>/delete/` | حذف وظیفه |
| GET/POST | `/api/tags/` | فهرست و ساخت برچسب |
| DELETE | `/api/tags/<id>/delete/` | حذف برچسب |

## انتشار روی سرور

راهنمای گام‌به‌گام انتشار روی VPS (Docker، nginx، HTTPS، پشتیبان‌گیری و به‌روزرسانی) در [docs/DEPLOY.md](docs/DEPLOY.md) آمده است. متغیرهای محیطی production در `.env.production.example` و نمونه تنظیم nginx در `deploy/nginx.conf.example` هستند.

## ساختار پروژه

```
config/      تنظیمات Django و آدرس‌های اصلی
task/        مدل‌ها، ویوها، API، محدودسازی تلاش‌ها، تست‌ها و دستور seed_demo
templates/   قالب‌های HTML
static/      CSS، JavaScript و کتابخانه‌های vendor
deploy/      نمونه تنظیم nginx
docs/        راهنمای انتشار و اسکرین‌شات‌ها
```