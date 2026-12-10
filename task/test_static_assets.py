from pathlib import Path

from django.conf import settings
from django.contrib.auth.models import User
from django.test import TestCase


class StaticAssetsTests(TestCase):
    def setUp(self):
        user = User.objects.create_user("assets-user", password="test-pass")
        self.client.force_login(user)

    def test_dashboard_uses_local_assets_only(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "cdn.jsdelivr.net")
        self.assertNotContains(response, "fonts.googleapis.com")

    def test_dashboard_static_tags_are_rendered(self):
        response = self.client.get("/")
        # اگر تگ static درست رندر نشود، متن خام آن تو صفحه می‌ماند
        self.assertNotContains(response, "{% static")
        self.assertContains(response, "/static/task/vendor/jquery.min.js")
        self.assertContains(response, "/static/task/vendor/Sortable.min.js")
        self.assertContains(response, "/static/task/vendor/persian-datepicker.min.css")

    def test_css_has_no_external_imports_and_font_file_exists(self):
        static_dir = Path(settings.BASE_DIR) / "static" / "task"
        for name in ("style.css", "auth.css"):
            css = (static_dir / "css" / name).read_text(encoding="utf-8")
            self.assertNotIn("googleapis", css)
            self.assertNotIn("@import", css)
        self.assertTrue((static_dir / "fonts" / "Vazirmatn-variable.woff2").exists())
