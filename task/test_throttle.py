from unittest import mock

from django.core.cache import cache
from django.test import RequestFactory, SimpleTestCase, TestCase, override_settings

from task.throttle import Throttle, get_client_ip


class ThrottleTests(TestCase):
    def setUp(self):
        cache.clear()
        self.throttle = Throttle("test", limit=3, window=60)

    def test_blocks_after_limit(self):
        for _ in range(2):
            self.throttle.hit("sara")
        self.assertFalse(self.throttle.is_blocked("sara"))
        self.throttle.hit("sara")
        self.assertTrue(self.throttle.is_blocked("sara"))
        self.assertGreater(self.throttle.retry_after("sara"), 0)

    def test_identifiers_are_independent_and_case_insensitive(self):
        for _ in range(3):
            self.throttle.hit("Sara")
        self.assertTrue(self.throttle.is_blocked("sara"))
        self.assertFalse(self.throttle.is_blocked("ali"))

    def test_reset_clears_counter(self):
        for _ in range(3):
            self.throttle.hit("sara")
        self.throttle.reset("sara")
        self.assertFalse(self.throttle.is_blocked("sara"))

    def test_window_expires(self):
        # فقط ارجاع time داخل ماژول throttle را mock می‌کنیم؛ کش از ساعت واقعی
        # استفاده می‌کند و نباید تحت تأثیر قرار بگیرد.
        with mock.patch("task.throttle.time") as fake_time:
            fake_time.time.return_value = 1000.0
            for _ in range(3):
                self.throttle.hit("sara")
            self.assertTrue(self.throttle.is_blocked("sara"))

            fake_time.time.return_value = 1061.0
            self.assertFalse(self.throttle.is_blocked("sara"))
            self.assertEqual(self.throttle.hit("sara"), 1)


class ClientIpTests(SimpleTestCase):
    def _request(self, **meta):
        return RequestFactory().get("/", **meta)

    def test_uses_remote_addr_by_default_and_ignores_spoofed_header(self):
        request = self._request(REMOTE_ADDR="1.1.1.1", HTTP_X_FORWARDED_FOR="9.9.9.9")
        self.assertEqual(get_client_ip(request), "1.1.1.1")

    @override_settings(NUM_PROXIES=1)
    def test_uses_last_forwarded_entry_behind_one_proxy(self):
        request = self._request(
            REMOTE_ADDR="10.0.0.1", HTTP_X_FORWARDED_FOR="6.6.6.6, 2.2.2.2"
        )
        self.assertEqual(get_client_ip(request), "2.2.2.2")
