"""ワールドのサムネイル画像：ワールドの隣の画像・右クリックで設定した画像・VRC Search の画像。"""

import json
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from io import BytesIO

from .constants import (API_MIN_INTERVAL, API_MISS_RETRY_SECONDS, CUSTOM_THUMB_MAX,
                        IMAGE_EXTENSIONS, VRC_SEARCH_API, VRC_SEARCH_USER_AGENT)
from .imaging import Image
from .utils import world_id_from_path, world_stem


MISSES_NAME = "api_misses.json"  # VRC Search で見つからなかったワールドの記録（キャッシュ内）


class ThumbnailStore:
    """サムネイル画像の場所を決める。優先順位：右クリック設定 → ワールド隣の画像 → VRC Search。

    VRC Search で見つからなかったワールドは日時を記録し、API_MISS_RETRY_SECONDS の間は
    探し直さない（起動のたびに同じワールドを問い合わせて API を使い続けないため）。
    """

    def __init__(self, cache_dir):
        self.cache_dir = cache_dir
        os.makedirs(self.cache_dir, exist_ok=True)
        self._lock = threading.Lock()  # 見つからなかった記録は裏のスレッドからも書く
        self._misses = self._load_misses()

    # ---- 場所 -----------------------------------------------------------
    @staticmethod
    def find_local(world_path):
        """ワールドファイルと同じ名前の画像（同じフォルダー、または thumbnails フォルダー）。"""
        folder = os.path.dirname(world_path)
        stem = world_stem(world_path)
        for ext in IMAGE_EXTENSIONS:
            candidate = os.path.join(folder, stem + ext)
            if os.path.isfile(candidate):
                return candidate
        thumb_dir = os.path.join(folder, "thumbnails")
        for ext in IMAGE_EXTENSIONS:
            candidate = os.path.join(thumb_dir, stem + ext)
            if os.path.isfile(candidate):
                return candidate
        return None

    @staticmethod
    def _safe_cache_name(world_path):
        return re.sub(r"[^A-Za-z0-9_.-]", "_", os.path.basename(world_path))

    def api_cache_path(self, world_path):
        """VRC Searchから取得した画像： <ワールドファイル名>.vrcw.jpg"""
        return os.path.join(self.cache_dir, self._safe_cache_name(world_path) + ".jpg")

    def custom_cache_path(self, world_path):
        """右クリックで設定した画像： <ワールドファイル名>.vrcw.custom.jpg"""
        return os.path.join(self.cache_dir, self._safe_cache_name(world_path) + ".custom.jpg")

    def has_custom(self, world_path):
        return os.path.isfile(self.custom_cache_path(world_path))

    def resolve(self, world_path):
        # 優先順位：右クリック設定 → ワールド隣の画像 → VRC Search → なし
        custom = self.custom_cache_path(world_path)
        if os.path.isfile(custom):
            return custom
        local = self.find_local(world_path)
        if local:
            return local
        cached = self.api_cache_path(world_path)
        return cached if os.path.isfile(cached) else None

    def has_local_or_custom(self, world_path):
        """右クリックで設定した画像か、ワールド隣の画像があるか（VRC Search を使わない）。"""
        return (os.path.isfile(self.custom_cache_path(world_path))
                or self.find_local(world_path) is not None)

    def needs_lookup(self, world_path):
        """画像が1つも無く、最近 VRC Search で見つからなかったワールドでもない（探す対象）か。"""
        return (not self.has_local_or_custom(world_path)
                and not os.path.isfile(self.api_cache_path(world_path))
                and not self.recently_missed(world_path))

    # ---- VRC Search で見つからなかった記録 ------------------------------------
    @property
    def misses_path(self):
        return os.path.join(self.cache_dir, MISSES_NAME)

    def _load_misses(self):
        try:
            with open(self.misses_path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError):
            return {}
        if not isinstance(data, dict):
            return {}
        return {k: v for k, v in data.items()
                if isinstance(k, str) and isinstance(v, (int, float)) and not isinstance(v, bool)}

    def _save_misses(self):
        """呼ぶ側で self._lock を取っておくこと。保存できなくても動作は続ける。"""
        tmp_path = self.misses_path + ".tmp"
        try:
            os.makedirs(self.cache_dir, exist_ok=True)
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(self._misses, f, ensure_ascii=False, indent=1, sort_keys=True)
            os.replace(tmp_path, self.misses_path)
        except OSError:
            pass

    def recently_missed(self, world_path, now=None):
        with self._lock:
            when = self._misses.get(self._safe_cache_name(world_path))
        if when is None:
            return False
        now = time.time() if now is None else now
        return 0 <= now - when < API_MISS_RETRY_SECONDS

    def mark_missed(self, world_path):
        with self._lock:
            self._misses[self._safe_cache_name(world_path)] = time.time()
            self._save_misses()

    def clear_missed(self, world_path):
        with self._lock:
            if self._misses.pop(self._safe_cache_name(world_path), None) is not None:
                self._save_misses()

    def forget_api(self, world_path):
        """VRC Search の画像と「見つからなかった」記録を消す（次の検索で取り直す）。"""
        try:
            os.remove(self.api_cache_path(world_path))
        except OSError:
            pass
        self.clear_missed(world_path)

    def follow_move(self, old_path, new_path):
        """ワールドファイルの移動・名前の変更に、キャッシュの画像と記録を付いていかせる
        （画像はファイル名で保存しているため）。移動先に画像があればそちらを残す。"""
        for cache_path in (self.custom_cache_path, self.api_cache_path):
            src, dst = cache_path(old_path), cache_path(new_path)
            if src == dst or not os.path.isfile(src) or os.path.exists(dst):
                continue
            try:
                os.replace(src, dst)
            except OSError:
                pass
        with self._lock:
            old_key, new_key = self._safe_cache_name(old_path), self._safe_cache_name(new_path)
            if old_key != new_key and old_key in self._misses and new_key not in self._misses:
                self._misses[new_key] = self._misses.pop(old_key)
                self._save_misses()

    # ---- 右クリックで設定する画像 ----------------------------------------
    def save_custom(self, world_path, image_path):
        """画像を 16:9 の枠の縦と横の両方が埋まるまで（縦横比は保ったまま）拡大・縮小し、
        はみ出た部分は中央を残して切り取ってキャッシュへ保存する（読めない画像などは例外）。"""
        width, height = CUSTOM_THUMB_MAX, CUSTOM_THUMB_MAX * 9 // 16
        with Image.open(image_path) as source:
            rgba = source.convert("RGBA")
            scale = max(width / rgba.width, height / rgba.height)
            size = (max(width, round(rgba.width * scale)), max(height, round(rgba.height * scale)))
            rgba = rgba.resize(size, Image.Resampling.LANCZOS)
            left, top = (size[0] - width) // 2, (size[1] - height) // 2
            rgba = rgba.crop((left, top, left + width, top + height))
            canvas = Image.new("RGB", (width, height), "#20232a")  # 透明な部分の背景
            canvas.paste(rgba, mask=rgba.split()[3])
            os.makedirs(self.cache_dir, exist_ok=True)
            canvas.save(self.custom_cache_path(world_path), "JPEG", quality=90)

    def remove_custom(self, world_path):
        try:
            os.remove(self.custom_cache_path(world_path))
        except OSError:
            pass

    # ---- VRC Search -------------------------------------------------------
    @staticmethod
    def world_id_from_path(world_path):
        """ファイル名または同名JSONからwrld_...を探す。"""
        return world_id_from_path(world_path)

    def fetch_from_api(self, world_path):
        """VRC SearchでIDまたはファイル名から公開ワールドを検索し、画像をキャッシュ。

        名前で探すときは、名前が完全に一致するワールドだけを使う（別のワールドの画像を
        付けないため）。見つからなかったときは記録して、しばらく探し直さない。
        通信エラーや壊れた応答のときは記録しない（次の起動で探し直す）。"""
        cache_path = self.api_cache_path(world_path)
        if os.path.isfile(cache_path):
            return cache_path
        if Image is None:
            return None

        world_id = self.world_id_from_path(world_path)
        headers = {
            "User-Agent": VRC_SEARCH_USER_AGENT,
            "Accept": "application/json",
            "Accept-Encoding": "gzip",
        }

        def api_get(url):
            request = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(request, timeout=15) as response:
                raw = response.read()
                if response.info().get("Content-Encoding") == "gzip":
                    import gzip
                    raw = gzip.decompress(raw)
                return json.loads(raw.decode("utf-8"))

        try:
            if world_id:
                try:
                    data = api_get(f"{VRC_SEARCH_API}/worlds/{urllib.parse.quote(world_id, safe='')}")
                except urllib.error.HTTPError as exc:
                    if exc.code == 404:  # 公開されていない（または削除された）ワールド
                        self.mark_missed(world_path)
                    return None
                world = data.get("world", data) if isinstance(data, dict) else None
                thumbnail_url = (world.get("thumbnail") or world.get("image")
                                 if isinstance(world, dict) else None)
            else:
                query = world_stem(world_path)
                query = re.sub(r"[_-]+", " ", query).strip()
                if not query:
                    return None
                url = VRC_SEARCH_API + "/worlds/search?" + urllib.parse.urlencode(
                    {"q": query, "size": 10, "page": 1}
                )
                data = api_get(url)
                items = data.get("items") if isinstance(data, dict) else None
                if not isinstance(items, list):
                    return None  # 想定外の応答（記録せず、次の起動で探し直す）

                norm = lambda s: re.sub(r"[^a-z0-9ぁ-んァ-ヶ一-龠]", "", s.lower())
                target = norm(query)
                exact = [w for w in items if isinstance(w, dict)
                         and isinstance(w.get("name"), str) and norm(w["name"]) == target]
                thumbnail_url = exact[0].get("thumbnail") if exact and target else None

            if not isinstance(thumbnail_url, str) or not thumbnail_url.startswith("https://"):
                self.mark_missed(world_path)
                return None

            image_request = urllib.request.Request(
                thumbnail_url,
                headers={"User-Agent": VRC_SEARCH_USER_AGENT}
            )
            with urllib.request.urlopen(image_request, timeout=20) as response:
                image_data = response.read()

            with Image.open(BytesIO(image_data)) as im:
                im.convert("RGB").save(cache_path, "JPEG", quality=90)
            self.clear_missed(world_path)
            return cache_path
        except Exception:
            return None


class ThumbnailLookup:
    """画像が無いワールドを、裏で順番に VRC Search で探す（APIは最大5回/分）。

    結果は call_soon（Tk の after など、画面側のスレッドで実行する関数）経由で知らせる。
    探している途中に start() を呼ぶと、まだ並んでいないワールドだけを後ろに足す。
    """

    def __init__(self, store, call_soon):
        self.store = store
        self._call_soon = call_soon
        self.running = False
        self._last_request = 0.0
        self._lock = threading.Lock()
        self._queue = []
        self._current = None
        self._alive = False  # 裏のスレッドが動いているか
        self._found = 0
        self._on_found = None
        self._on_finish = None

    def start(self, worlds, on_start, on_found, on_finish):
        """探す対象があれば始めて on_start(件数) を呼ぶ。1件見つかるごとに on_found()、
        終わったら on_finish(見つかった件数)。Pillowなし・対象なしなら何もしない。
        すでに探している途中なら、新しい対象を後ろに足して on_start(足した件数) を呼ぶ。"""
        if Image is None:
            return
        with self._lock:
            waiting = set(self._queue)
            if self._current is not None:
                waiting.add(self._current)
            pending = [p for p in dict.fromkeys(worlds)
                       if p not in waiting and self.store.needs_lookup(p)]
            if not pending:
                return
            self._queue.extend(pending)
            self._on_found, self._on_finish = on_found, on_finish
            spawn = not self._alive
            if spawn:
                self._alive = True
                self._found = 0
            self.running = True
            remaining = len(self._queue)
        if on_start is not None:
            on_start(remaining)
        if spawn:
            threading.Thread(target=self._worker, daemon=True).start()

    def _worker(self):
        while True:
            with self._lock:
                if not self._queue:
                    self._current = None
                    self._alive = False
                    found, on_finish = self._found, self._on_finish
                    break
                path = self._current = self._queue.pop(0)
            wait = API_MIN_INTERVAL - (time.time() - self._last_request)
            if wait > 0:
                time.sleep(wait)
            self._last_request = time.time()
            if self.store.fetch_from_api(path):
                with self._lock:
                    self._found += 1
                    on_found = self._on_found
                if on_found is not None:
                    self._call_soon(on_found)

        def finish():
            with self._lock:
                if self._alive:  # 終わる前に新しい対象が足され、また動き出した
                    return
                self.running = False
            if on_finish is not None:
                on_finish(found)
        self._call_soon(finish)
