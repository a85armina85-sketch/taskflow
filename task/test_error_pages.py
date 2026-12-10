from django.template.loader import render_to_string
from django.test import TestCase


class ErrorPageTests(TestCase):
    def test_404_uses_custom_template(self):
        response = self.client.get("/this-page-does-not-exist/")
        self.assertContains(response, "این صفحه پیدا نشد", status_code=404)

    def test_500_template_renders_without_context(self):
        html = render_to_string("500.html")
        self.assertIn("مشکلی از سمت ما پیش اومد", html)
