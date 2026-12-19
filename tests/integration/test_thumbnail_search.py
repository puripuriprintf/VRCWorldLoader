"""VRC Search でのサムネイル探し（通信は差し替える）と、裏で順番に探す ThumbnailLookup。"""

import gzip
import io
import json
import time
import urllib.error
import urllib.parse
from unittest import mock

from PIL import Image

from tests.helpers import TempDirTest

import vrcwl.thumbnails as thumbmod
from vrcwl.constants import API_MISS_RETRY_SECONDS
from vrcwl.thumbnails import ThumbnailLookup, ThumbnailStore

API = thumbmod.VRC_SEARCH_API


def png_bytes():
    buf = io.BytesIO()
    Image.new("RGB", (64, 36), "green").save(buf, "PNG")
    return buf.getvalue()


PNG = png_bytes()


class FakeResp:
    def __init__(self, body, gz=False):
        self.body = gzip.compress(body) if gz else body
        self.gz = gz

    def read(self):
        return self.body

    def info(self):
        return {"Content-Encoding": "gzip"} if self.gz else {}

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def search_result(*items):
    return FakeResp(json.dumps({"items": [{"name": n, "thumbnail": u} for n, u in items]}).encode())


class ApiTest(TempDirTest):
    def setUp(self):
        super().setUp()
        self.calls = []
        self.responses = {}
        patcher = mock.patch.object(thumbmod.urllib.request, "urlopen", self.fake_urlopen)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.cache = self.make_dir("cache")
        self.store = ThumbnailStore(self.cache)

    def fake_urlopen(self, req, timeout=None):
        url = req.full_url
        self.calls.append((url, dict(req.header_items())))
        for prefix, body in self.responses.items():
            if url.startswith(prefix):
                if isinstance(body, Exception):
                    raise body
                return body() if callable(body) else body
        raise OSError("unexpected url " + url)

    def world(self, name):
        return self.make_file("w", name + ".vrcw", data=b"")

    def urls(self):
        return [u for u, _h in self.calls]

    def test_by_id_gzip_and_cache(self):
        w = self.world("wrld_12345678-aaaa-bbbb-cccc-1234567890ab")
        self.responses = {API + "/worlds/wrld_12345678": FakeResp(json.dumps(
            {"world": {"thumbnail": "https://img.example/1.png"}}).encode(), gz=True),
            "https://img.example/1.png": FakeResp(PNG)}
        got = self.store.fetch_from_api(w)
        self.assertEqual(got, self.store.api_cache_path(w))
        self.assertTrue(all("User-agent" in h for _u, h in self.calls))
        n = len(self.calls)
        self.store.fetch_from_api(w)
        self.assertEqual(len(self.calls), n, "2 回目はキャッシュを使い通信しない")

    def test_by_name_exact_match(self):
        w = self.world("Sunset_Cafe-Night")
        self.responses = {API + "/worlds/search": lambda: search_result(
            ("Other", "https://img.example/other.png"),
            ("Sunset Cafe Night", "https://img.example/exact.png")),
            "https://img.example/exact.png": FakeResp(PNG)}
        got = self.store.fetch_from_api(w)
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.urls()[0]).query)
        self.assertEqual(q.get("q"), ["Sunset Cafe Night"])  # _ と - は空白に
        self.assertTrue(got)
        self.assertEqual(self.urls()[-1], "https://img.example/exact.png")

    def test_not_exact_is_not_used_and_recorded(self):
        w = self.world("Sunset Cafe")
        self.responses = {API + "/worlds/search": lambda: search_result(
            ("Sunset Cafe Remastered", "https://img.example/other.png")),
            "https://img.example/": FakeResp(PNG)}
        self.assertIsNone(self.store.fetch_from_api(w))
        self.assertFalse(any(u.startswith("https://img.example/") for u in self.urls()))
        self.assertTrue(self.store.recently_missed(w))
        self.assertFalse(self.store.needs_lookup(w))
        self.assertTrue(ThumbnailStore(self.cache).recently_missed(w))
        self.assertFalse(self.store.recently_missed(w, now=time.time() + API_MISS_RETRY_SECONDS + 1))
        # 一致すれば保存。取り直しは画像と記録の両方を消す
        self.responses = {API + "/worlds/search": lambda: search_result(
            ("Sunset Cafe", "https://img.example/ok.png")), "https://img.example/ok.png": FakeResp(PNG)}
        self.store.clear_missed(w)
        self.assertTrue(self.store.fetch_from_api(w))
        self.store.mark_missed(w)
        self.store.forget_api(w)
        self.assertFalse(self.store.has_local_or_custom(w))
        self.assertTrue(self.store.needs_lookup(w))

    def test_empty_result_is_recorded(self):
        w = self.world("Nothing Here")
        self.responses = {API + "/worlds/search": FakeResp(b'{"items": []}')}
        self.assertIsNone(self.store.fetch_from_api(w))
        self.assertTrue(self.store.recently_missed(w))

    def test_insecure_image_is_not_fetched(self):
        w = self.world("Nothing")
        self.responses = {API + "/worlds/search": search_result(("Nothing", "http://insecure/x.png"))}
        self.assertIsNone(self.store.fetch_from_api(w))

    def test_errors_are_not_recorded(self):
        w = self.world("Network Down")
        cases = {
            "通信エラー": {API: OSError("network down")},
            "壊れた応答": {API + "/worlds/search": FakeResp(b"<html>")},
            "想定外の形": {API + "/worlds/search": FakeResp(b'{"unexpected": 1}')},
            "画像の取得に失敗": {API + "/worlds/search": search_result(("Network Down", "https://img.example/x.png")),
                          "https://img.example/x.png": OSError("image down")},
        }
        for name, responses in cases.items():
            with self.subTest(name):
                self.responses = responses
                self.assertIsNone(self.store.fetch_from_api(w))
                self.assertFalse(self.store.recently_missed(w))
                self.assertTrue(self.store.needs_lookup(w))

    def test_http_status_by_id(self):
        gone = self.world("Gone_wrld_11111111-aaaa")
        self.responses = {API + "/worlds/wrld_": urllib.error.HTTPError(API, 404, "Not Found", {}, None)}
        self.assertIsNone(self.store.fetch_from_api(gone))
        self.assertTrue(self.store.recently_missed(gone), "404 は記録する")
        busy = self.world("Busy_wrld_22222222-bbbb")
        self.responses = {API + "/worlds/wrld_": urllib.error.HTTPError(API, 500, "Server Error", {}, None)}
        self.assertIsNone(self.store.fetch_from_api(busy))
        self.assertFalse(self.store.recently_missed(busy), "500 は記録しない")


class LookupTest(TempDirTest):
    """裏で順番に探す（待ち時間は 0 にする）。"""

    def setUp(self):
        super().setUp()
        patcher = mock.patch.object(thumbmod, "API_MIN_INTERVAL", 0)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.store = ThumbnailStore(self.make_dir("cache"))
        self.queue = []
        self.lookup = ThumbnailLookup(self.store, self.queue.append)
        self.with_image = self.make_file("w", "Pic.vrcw")
        self.make_file("w", "Pic.png")
        self.worlds = [self.make_file("w", n + ".vrcw") for n in ("A", "B", "C")]

    def run_queue_until(self, done, seconds=5):
        deadline = time.time() + seconds
        while time.time() < deadline and not done():
            for fn in list(self.queue):
                self.queue.remove(fn)
                fn()
            time.sleep(0.01)

    def test_only_worlds_without_image(self):
        fetched, events = [], {"found": 0}
        self.store.fetch_from_api = lambda p: (fetched.append(p), p == self.worlds[0])[1]
        self.lookup.start([self.with_image] + self.worlds[:2], on_start=lambda n: events.__setitem__("start", n),
                          on_found=lambda: events.__setitem__("found", events["found"] + 1),
                          on_finish=lambda f: events.__setitem__("finish", f))
        self.assertTrue(self.lookup.running)
        self.run_queue_until(lambda: "finish" in events)
        self.assertEqual(sorted(fetched), sorted(self.worlds[:2]))
        self.assertEqual((events["start"], events["found"], events["finish"]), (2, 1, 1))
        self.assertFalse(self.lookup.running)

    def test_nothing_to_look_up(self):
        started = []
        self.lookup.start([self.with_image], on_start=started.append, on_found=None, on_finish=None)
        self.assertEqual(started, [])
        self.assertFalse(self.lookup.running)

    def test_add_while_running(self):
        gate, fetched, starts, finishes = [], [], [], []

        def slow_fetch(path):
            while not gate:
                time.sleep(0.01)
            fetched.append(path)
            return False

        self.store.fetch_from_api = slow_fetch
        a, b, c = self.worlds
        self.lookup.start([a, b], on_start=starts.append, on_found=None, on_finish=finishes.append)
        time.sleep(0.05)
        self.lookup.start([a, b, c, c], on_start=starts.append, on_found=None, on_finish=finishes.append)
        self.assertEqual(starts, [2, 2], "並んでいないものだけ足す（重複も足さない）")
        gate.append(1)
        self.run_queue_until(lambda: finishes)
        self.assertEqual(fetched, [a, b, c])
        self.assertEqual(finishes, [0])
        self.assertFalse(self.lookup.running)
