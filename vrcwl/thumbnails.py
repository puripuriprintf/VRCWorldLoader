"""ワールドのサムネイル画像：ワールドの隣の画像・右クリックで設定した画像・VRC Search の画像。"""

import json
import os
import re
import threading
import time
import urllib.parse
import urllib.request
from io import BytesIO

from .constants import (API_MIN_INTERVAL, CUSTOM_THUMB_MAX, IMAGE_EXTENSIONS,
                        VRC_SEARCH_API, VRC_SEARCH_USER_AGENT)
from .imaging import Image
from .utils import world_stem


class ThumbnailStore:
    """サムネイル画像の場所を決める。優先順位：右クリック設定 → ワールド隣の画像 → VRC Search。"""

    def __init__(self, cache_dir):
        self.cache_dir = cache_dir
        os.makedirs(self.cache_dir, exist_ok=True)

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

    def needs_lookup(self, world_path):
        """画像が1つも無い（VRC Searchで探す対象）か。"""
        return (not os.path.isfile(self.custom_cache_path(world_path))
                and self.find_local(world_path) is None
                and not os.path.isfile(self.api_cache_path(world_path)))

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
        name = os.path.basename(world_path)
        match = re.search(r"(wrld_[0-9a-fA-F-]{8,})", name)
        if match:
            return match.group(1)

        stem = os.path.splitext(world_path)[0]
        for json_path in (stem + ".json", stem + ".vrcw.json"):
            if os.path.isfile(json_path):
                try:
                    with open(json_path, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    for key in ("id", "world_id", "worldId"):
                        value = data.get(key)
                        if isinstance(value, str) and value.startswith("wrld_"):
                            return value
                except Exception:
                    pass
        return None

    def fetch_from_api(self, world_path):
        """VRC SearchでIDまたはファイル名から公開ワールドを検索し、画像をキャッシュ。"""
        cache_path = self.api_cache_path(world_path)
        if os.path.isfile(cache_path):
            return cache_path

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
                data = api_get(f"{VRC_SEARCH_API}/worlds/{urllib.parse.quote(world_id, safe='')}")
                world = data.get("world", data)
                thumbnail_url = world.get("thumbnail") or world.get("image")
            else:
                query = world_stem(world_path)
                query = re.sub(r"[_-]+", " ", query).strip()
                if not query:
                    return None
                url = VRC_SEARCH_API + "/worlds/search?" + urllib.parse.urlencode(
                    {"q": query, "size": 10, "page": 1}
                )
                data = api_get(url)
                items = data.get("items", [])
                if not items:
                    return None

                norm = lambda s: re.sub(r"[^a-z0-9ぁ-んァ-ヶ一-龠]", "", s.lower())
                target = norm(query)
                exact = [w for w in items if norm(w.get("name", "")) == target]
                candidate = exact[0] if exact else items[0]
                thumbnail_url = candidate.get("thumbnail")

            if not thumbnail_url or not thumbnail_url.startswith("https://"):
                return None

            image_request = urllib.request.Request(
                thumbnail_url,
                headers={"User-Agent": VRC_SEARCH_USER_AGENT}
            )
            with urllib.request.urlopen(image_request, timeout=20) as response:
                image_data = response.read()

            if Image is None:
                return None
            with Image.open(BytesIO(image_data)) as im:
                im.convert("RGB").save(cache_path, "JPEG", quality=90)
            return cache_path
        except Exception:
            return None


class ThumbnailLookup:
    """画像が無いワールドを、裏で順番に VRC Search で探す（APIは最大5回/分）。

    結果は call_soon（Tk の after など、画面側のスレッドで実行する関数）経由で知らせる。
    """

    def __init__(self, store, call_soon):
        self.store = store
        self._call_soon = call_soon
        self.running = False
        self._last_request = 0.0

    def start(self, worlds, on_start, on_found, on_finish):
        """探す対象があれば始めて on_start(件数) を呼ぶ。1件見つかるごとに on_found()、
        終わったら on_finish(見つかった件数)。実行中・Pillowなし・対象なしなら何もしない。"""
        if self.running or Image is None:
            return
        pending = [p for p in worlds if self.store.needs_lookup(p)]
        if not pending:
            return

        self.running = True
        on_start(len(pending))

        def worker():
            found = 0
            for path in pending:
                wait = API_MIN_INTERVAL - (time.time() - self._last_request)
                if wait > 0:
                    time.sleep(wait)
                self._last_request = time.time()
                if self.store.fetch_from_api(path):
                    found += 1
                    self._call_soon(on_found)

            def finish():
                self.running = False
                on_finish(found)
            self._call_soon(finish)

        threading.Thread(target=worker, daemon=True).start()
