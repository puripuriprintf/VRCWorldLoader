"""更新のお知らせ：バージョンの比べ方と、GitHub の応答の読み方（通信はしない）。"""

import io
import json
import threading
import unittest
import urllib.error
from unittest import mock

import tests.helpers  # noqa: F401  （vrcwl を読めるようにする）

from vrcwl import updates
from vrcwl.constants import GITHUB_RELEASES_URL


def fake_response(data):
    """urlopen の代わりに返す応答（with で使える BytesIO）。"""
    return io.BytesIO(data if isinstance(data, bytes) else json.dumps(data).encode("utf-8"))


class VersionTest(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(updates.parse_version("v1.2.3"), (1, 2, 3))
        self.assertEqual(updates.parse_version("2.0"), (2, 0, 0))
        self.assertEqual(updates.parse_version(" V3 "), (3, 0, 0))
        for bad in ("", "latest", "1.2.3-beta", None, 5, "1..2"):
            self.assertIsNone(updates.parse_version(bad), bad)

    def test_is_newer(self):
        self.assertTrue(updates.is_newer("v1.1.1", "1.1.0"))
        self.assertTrue(updates.is_newer("2.0.0", "1.9.9"))
        self.assertTrue(updates.is_newer("1.10.0", "1.9.0"))  # 文字ではなく数で比べる
        self.assertFalse(updates.is_newer("1.1.0", "1.1.0"))
        self.assertFalse(updates.is_newer("1.0.9", "1.1.0"))
        self.assertFalse(updates.is_newer("nonsense", "1.1.0"))


class FetchTest(unittest.TestCase):
    def fetch_with(self, response=None, error=None):
        def fake_urlopen(req, timeout=None):
            self.request = req
            if error is not None:
                raise error
            return fake_response(response)
        with mock.patch.object(updates.urllib.request, "urlopen", fake_urlopen):
            return updates.fetch_latest()

    def test_ok(self):
        url = GITHUB_RELEASES_URL + "/tag/v2.0.0"
        self.assertEqual(self.fetch_with({"tag_name": "v2.0.0", "html_url": url}), ("2.0.0", url))
        self.assertIn("VRCWorldLoader/", self.request.get_header("User-agent"))

    def test_foreign_url_is_not_used(self):
        got = self.fetch_with({"tag_name": "v2.0.0", "html_url": "https://example.com/x"})
        self.assertEqual(got, ("2.0.0", GITHUB_RELEASES_URL + "/latest"))

    def test_bad_responses(self):
        self.assertIsNone(self.fetch_with({"tag_name": "nightly"}))
        self.assertIsNone(self.fetch_with([1, 2]))
        self.assertIsNone(self.fetch_with(b"not json"))

    def test_network_errors(self):
        self.assertIsNone(self.fetch_with(error=urllib.error.URLError("offline")))
        self.assertIsNone(self.fetch_with(error=TimeoutError()))
        self.assertIsNone(self.fetch_with(error=urllib.error.HTTPError(
            "u", 403, "rate limited", {}, None)))


class BackgroundTest(unittest.TestCase):
    def run_check(self, latest):
        got, done = [], threading.Event()
        with mock.patch.object(updates, "fetch_latest", lambda: latest):
            thread = updates.check_in_background(lambda v, u: got.append((v, u)),
                                                 lambda fn: (fn(), done.set()))
            thread.join(5)
        return got

    def test_newer_is_reported(self):
        self.assertEqual(self.run_check(("99.0.0", "u")), [("99.0.0", "u")])

    def test_same_or_none_is_quiet(self):
        self.assertEqual(self.run_check((updates.APP_VERSION, "u")), [])
        self.assertEqual(self.run_check(None), [])


if __name__ == "__main__":
    unittest.main()
