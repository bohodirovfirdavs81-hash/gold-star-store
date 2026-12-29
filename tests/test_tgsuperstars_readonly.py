import json
import unittest
from unittest.mock import patch

import tgsuperstars


class TgSuperstarsReadOnlyTests(unittest.TestCase):
    def test_missing_key_fails_without_network(self):
        with patch.dict("os.environ", {"TGSUPERSTARS_API_KEY": ""}):
            with patch("urllib.request.build_opener") as opener:
                with self.assertRaises(tgsuperstars.TgSuperstarsError) as ctx:
                    tgsuperstars.list_products()
        self.assertEqual(ctx.exception.code, "not_configured")
        opener.assert_not_called()

    def test_catalog_request_is_get_and_uses_bearer(self):
        class Response:
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def read(self, limit):
                return b'{"ok": true, "products": []}'

        class Opener:
            def open(self, request, timeout):
                self.request = request
                self.timeout = timeout
                return Response()

        fake = Opener()
        with patch.dict("os.environ", {"TGSUPERSTARS_API_KEY": "test-key"}):
            with patch("urllib.request.build_opener", return_value=fake):
                result = tgsuperstars.list_products()

        self.assertTrue(result["ok"])
        self.assertEqual(fake.request.get_method(), "GET")
        self.assertEqual(fake.request.get_header("Authorization"), "Bearer test-key")
        self.assertTrue(fake.request.full_url.endswith("/products"))

    def test_invalid_json_is_rejected(self):
        class Response:
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def read(self, limit):
                return b"not-json"

        class Opener:
            def open(self, request, timeout):
                return Response()

        with patch.dict("os.environ", {"TGSUPERSTARS_API_KEY": "test-key"}):
            with patch("urllib.request.build_opener", return_value=Opener()):
                with self.assertRaises(tgsuperstars.TgSuperstarsError) as ctx:
                    tgsuperstars.list_products()
        self.assertEqual(ctx.exception.code, "bad_response")


if __name__ == "__main__":
    unittest.main()
