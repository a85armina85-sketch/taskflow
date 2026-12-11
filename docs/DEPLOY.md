# راهنمای انتشار روی VPS

این راهنما برای یک سرور اوبونتو (۲۲.۰۴ یا جدیدتر) با Docker و nginx نوشته شده است. هر سرویس ابری یا VPS دیگری که Docker را پشتیبانی کند هم همین مراحل را دارد؛ فقط ابزار ساخت گواهی و پنل آن فرق می‌کند.

## پیش‌نیازها

- یک دامنه که رکورد A آن به IP سرور اشاره می‌کند
- دسترسی SSH با کاربر غیر root که `sudo` دارد
- پورت‌های ۸۰ و ۴۴۳ باز در فایروال سرور

## ۱. نصب Docker و nginx

```bash
sudo apt update
sudo apt install -y docker.io docker-compose-v2 nginx certbot python3-certbot-nginx git
sudo usermod -aG docker $USER      # بعد از آن یک‌بار خارج و دوباره وارد شوید
```

## ۲. دریافت پروژه و تنظیم محیط

```bash
git clone https://github.com/a85armina85-sketch/taskflow.git taskflow && cd taskflow
cp .env.production.example .env
python3 -c "import secrets; print(secrets.token_urlsafe(60))"   # خروجی را در DJANGO_SECRET_KEY بگذارید
nano .env
```

در `.env` این‌ها را حتماً تنظیم کنید:

- `DJANGO_SECRET_KEY` (رشته تصادفی بلند)
- `DJANGO_ALLOWED_HOSTS` و `DJANGO_CSRF_TRUSTED_ORIGINS` (با دامنه خودتان؛ آدرس‌های origin با `https://` شروع می‌شوند)
- `DB_PASSWORD` (رمز قوی)

فایل `.env` هرگز داخل git ذخیره نمی‌شود.

## ۳. اجرای برنامه

```bash
docker compose up -d --build
docker compose logs -f web        # باید gunicorn شروع به کار کند
```

هنگام شروع کانتینر، مهاجرت‌های دیتابیس، `createcachetable` و `collectstatic` خودکار اجرا می‌شوند. برنامه فقط روی `127.0.0.1:8000` شنود می‌کند و از بیرون مستقیم در دسترس نیست.

## ۴. nginx و HTTPS

```bash
sudo cp deploy/nginx.conf.example /etc/nginx/sites-available/taskflow
sudo nano /etc/nginx/sites-available/taskflow      # example.ir را با دامنه خود عوض کنید
```

برای گرفتن گواهی، ابتدا فقط بلوک پورت ۸۰ فایل را نگه دارید (یا از `certbot --nginx` استفاده کنید تا خودش تنظیم کند):

```bash
sudo certbot --nginx -d example.ir -d www.example.ir
sudo ln -s /etc/nginx/sites-available/taskflow /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
```

برنامه با هدر `X-Forwarded-Proto` تشخیص می‌دهد درخواست HTTPS بوده؛ nginx در نمونه همین هدر را می‌فرستد. اگر بین کاربر و برنامه بیش از یک پروکسی دارید، `NUM_PROXIES` را متناسب تغییر دهید.

## ۵. ساخت مدیر و (اختیاری) کاربر دمو

```bash
docker compose exec web python manage.py createsuperuser
docker compose exec web python manage.py seed_demo      # فقط اگر دمو عمومی می‌خواهید
```

کاربر دمو را فقط برای نسخه نمایشی بسازید و روی سرور واقعی با داده مشتری استفاده نکنید.

## پشتیبان‌گیری

```bash
docker compose exec -T db pg_dump -U taskflow taskflow > backup-$(date +%F).sql
```

این دستور را با `cron` اجرا کنید و فایل‌ها را بیرون از سرور هم نگه دارید. بازگردانی:

```bash
docker compose exec -T db psql -U taskflow taskflow < backup-2026-01-01.sql
```

## به‌روزرسانی

```bash
git pull
docker compose up -d --build
```

## بعد از پایدار شدن HTTPS

مقدار `SECURE_HSTS_SECONDS` در `config/settings.py` الان ۳۰ روز است. بعد از اینکه مطمئن شدید HTTPS پایدار است، می‌توانید آن را بیشتر کنید (مثلاً یک سال).

## سرویس‌های ابری ایرانی

برنامه یک `Dockerfile` استاندارد دارد؛ در هر سرویسی که از Docker یا PostgreSQL مدیریت‌شده پشتیبانی کند، متغیرهای فایل `.env.production.example` را در تنظیمات محیطی سرویس وارد کنید و `DB_HOST` را به آدرس دیتابیس بدهید. جزئیات پنل را از مستندات خود سرویس بگیرید.