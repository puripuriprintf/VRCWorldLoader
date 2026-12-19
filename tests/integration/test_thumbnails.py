"""サムネイル：画像の探し方・優先順位・設定した画像の切り取り・移動への追従（通信はしない）。"""

import os
import time

from PIL import Image, ImageDraw

from tests.helpers import TempDirTest

from vrcwl.constants import API_MISS_RETRY_SECONDS
from vrcwl.thumbnails import ThumbnailStore


class ThumbnailStoreTest(TempDirTest):
    def setUp(self):
        super().setUp()
        self.store = ThumbnailStore(self.make_dir("cache"))
        self.world = self.make_file("w", "Cafe.vrcw")

    def test_priority(self):
        self.assertIsNone(self.store.resolve(self.world))
        api = self.make_file("cache", "Cafe.vrcw.jpg")
        self.assertEqual(self.store.resolve(self.world), api)
        local = self.make_file("w", "thumbnails", "Cafe.png")
        self.assertEqual(self.store.resolve(self.world), local)
        custom = self.make_file("cache", "Cafe.vrcw.custom.jpg")
        self.assertEqual(self.store.resolve(self.world), custom)

    def test_misses_expire(self):
        self.assertTrue(self.store.needs_lookup(self.world))
        self.store.mark_missed(self.world)
        self.assertFalse(self.store.needs_lookup(self.world))
        later = time.time() + API_MISS_RETRY_SECONDS + 1
        self.assertFalse(self.store.recently_missed(self.world, now=later))
        # 保存した記録は、作り直しても残っている
        self.assertTrue(ThumbnailStore(self.path("cache")).recently_missed(self.world))
        self.store.forget_api(self.world)
        self.assertTrue(self.store.needs_lookup(self.world))

    def test_follow_move(self):
        custom = self.make_file("cache", "Cafe.vrcw.custom.jpg", data=b"custom")
        self.make_file("cache", "Cafe.vrcw.jpg", data=b"api")
        new = self.path("w", "Cafe Night.vrcw")
        self.store.follow_move(self.world, new)
        self.assertEqual(self.store.custom_cache_path(new),
                         self.path("cache", "Cafe_Night.vrcw.custom.jpg"))
        with open(self.store.custom_cache_path(new), "rb") as f:
            self.assertEqual(f.read(), b"custom")
        with open(self.store.api_cache_path(new), "rb") as f:
            self.assertEqual(f.read(), b"api")
        self.assertFalse(self.store.has_custom(self.world))
        self.assertNotEqual(custom, self.store.custom_cache_path(new))

    def test_follow_move_keeps_existing_image(self):
        self.make_file("cache", "Cafe.vrcw.custom.jpg", data=b"old")
        self.make_file("cache", "Other.vrcw.custom.jpg", data=b"there")
        self.store.follow_move(self.world, self.path("w", "Other.vrcw"))
        with open(self.path("cache", "Other.vrcw.custom.jpg"), "rb") as f:
            self.assertEqual(f.read(), b"there")

    def test_follow_move_carries_miss_record(self):
        self.store.mark_missed(self.world)
        new = self.path("w", "Renamed.vrcw")
        self.store.follow_move(self.world, new)
        self.assertTrue(self.store.recently_missed(new))
        self.assertFalse(self.store.recently_missed(self.world))


class LocalImageTest(TempDirTest):
    def setUp(self):
        super().setUp()
        self.store = ThumbnailStore(self.make_dir("cache"))

    def test_find_local(self):
        w1 = self.make_file("t", "World One.vrcw")
        w2 = self.make_file("t", "World Two.vrcw")
        w4 = self.make_file("t", "Four.vrcw")
        Image.new("RGB", (32, 18), "red").save(self.path("t", "World One.png"))
        os.makedirs(self.path("t", "thumbnails"))
        Image.new("RGB", (32, 18), "red").save(self.path("t", "thumbnails", "World Two.webp"))
        self.assertEqual(self.store.find_local(w1), self.path("t", "World One.png"))
        self.assertEqual(self.store.find_local(w2), self.path("t", "thumbnails", "World Two.webp"))
        self.assertIsNone(self.store.find_local(w4))
        self.assertFalse(self.store.needs_lookup(w1))
        self.assertTrue(self.store.needs_lookup(w4))
        self.assertTrue(self.store.has_local_or_custom(w1))
        self.assertFalse(self.store.has_local_or_custom(w4))

    def test_cache_name(self):
        w = self.path("t", "World One.vrcw")
        self.assertEqual(os.path.basename(self.store.api_cache_path(w)), "World_One.vrcw.jpg")


class CustomImageTest(TempDirTest):
    """設定した画像は 640x360（16:9）の枠いっぱいに拡大・縮小し、中央を残して切り取る。"""

    def setUp(self):
        super().setUp()
        self.store = ThumbnailStore(self.make_dir("cache"))
        self.make_dir("src")
        self.world = self.make_file("t", "World One.vrcw")
        Image.new("RGB", (32, 18), "red").save(self.path("t", "World One.png"))

    def save(self, name, im):
        p = self.path("src", name)
        im.save(p)
        wp = self.path("src", name + ".vrcw")
        self.store.save_custom(wp, p)
        return Image.open(self.store.custom_cache_path(wp)).convert("RGB")

    @staticmethod
    def near(px, rgb, tol=40):
        return all(abs(a - b) <= tol for a, b in zip(px, rgb))

    @staticmethod
    def banded(size, vertical):
        """端から順に 赤・緑・青 の3本の帯（中央が緑）。"""
        im = Image.new("RGB", size)
        d = ImageDraw.Draw(im)
        w, h = size
        for i, c in enumerate(["red", "lime", "blue"]):
            if vertical:
                d.rectangle((i * w // 3, 0, (i + 1) * w // 3, h), fill=c)
            else:
                d.rectangle((0, i * h // 3, w, (i + 1) * h // 3), fill=c)
        return im

    def test_set_and_reset(self):
        src = self.path("src", "blue.png")
        Image.new("RGB", (100, 100), "blue").save(src)
        self.store.save_custom(self.world, src)
        self.assertTrue(self.store.has_custom(self.world))
        self.assertEqual(self.store.resolve(self.world), self.store.custom_cache_path(self.world))
        self.store.remove_custom(self.world)
        self.assertFalse(self.store.has_custom(self.world))
        self.assertEqual(self.store.resolve(self.world), self.path("t", "World One.png"))
        self.store.remove_custom(self.world)  # 無い画像のリセットでも落ちない

    def test_unreadable_image_raises(self):
        bad = self.make_file("src", "bad.png", data=b"not an image")
        with self.assertRaises(Exception):
            self.store.save_custom(self.world, bad)
        self.assertFalse(self.store.has_custom(self.world))

    def test_fills_frame(self):
        for name, size in (("sq.png", (50, 50)), ("tall.png", (300, 1000)), ("wide.png", (3000, 400)),
                           ("exact169.png", (1920, 1080)), ("tiny.png", (1, 1)), ("huge.jpg", (6000, 4000))):
            with self.subTest(size=size):
                out = self.save(name, Image.new("RGB", size, "red"))
                self.assertEqual(out.size, (640, 360))
                for q in ((0, 0), (639, 0), (0, 359), (639, 359), (320, 180)):
                    self.assertTrue(self.near(out.getpixel(q), (255, 0, 0)), (q, out.getpixel(q)))

    def test_crops_center(self):
        out = self.save("wide_bands.png", self.banded((3000, 400), vertical=True))
        self.assertTrue(all(self.near(out.getpixel((x, 180)), (0, 255, 0)) for x in (2, 320, 637)))
        out = self.save("tall_bands.png", self.banded((300, 1000), vertical=False))
        self.assertTrue(all(self.near(out.getpixel((320, y)), (0, 255, 0)) for y in (2, 180, 357)))
        im = Image.new("RGB", (1600, 400), "white")
        ImageDraw.Draw(im).rectangle((780, 0, 819, 400), fill="black")  # ちょうど中央の黒い縦線
        bx = self.save("center_line.png", im).convert("L").point(lambda v: 255 if v < 128 else 0).getbbox()
        self.assertTrue(bx is not None and abs((bx[0] + bx[2]) / 2 - 320) <= 2, bx)

    def test_keeps_aspect_ratio(self):
        im = Image.new("RGB", (400, 400), "white")
        ImageDraw.Draw(im).ellipse((150, 150, 250, 250), fill="black")
        bx = self.save("circle.png", im).convert("L").point(lambda v: 255 if v < 128 else 0).getbbox()
        self.assertLessEqual(abs((bx[2] - bx[0]) - (bx[3] - bx[1])), 2, bx)

    def test_transparent_becomes_dark(self):
        out = self.save("transparent.png", Image.new("RGBA", (1600, 900), (0, 0, 0, 0)))
        self.assertTrue(self.near(out.getpixel((320, 180)), (0x20, 0x23, 0x2A), 8), out.getpixel((320, 180)))
