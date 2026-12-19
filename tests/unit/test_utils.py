"""小さな共通処理：検索の判定・表示の整形。"""

import re
import time
import unittest

import tests.helpers  # noqa: F401  （vrcwl を読めるようにする）

from vrcwl.utils import (ellipsize, fav_key, fmt_size, fmt_time, normalize_search, search_terms,
                         world_matches, world_stem)


class SearchTest(unittest.TestCase):
    def test_normalize(self):
        self.assertEqual(normalize_search("ＡＢＣ　ｶﾌｪ"), normalize_search("abc カフェ"))

    def test_terms(self):
        self.assertEqual(search_terms("  Sunset　CAFE "), ["sunset", "cafe"])
        self.assertEqual(search_terms("夜　カフェ"), ["夜", "カフェ"])
        self.assertEqual(search_terms(""), [])

    def test_matches(self):
        self.assertTrue(world_matches([], "x"))
        self.assertTrue(world_matches(search_terms("   "), "Alpha"))
        self.assertTrue(world_matches(search_terms("ALPHA"), "alpha_room"))
        self.assertTrue(world_matches(search_terms("ＡＬＰＨＡ"), "Alpha"))
        self.assertTrue(world_matches(search_terms("ph"), "Alpha"))
        self.assertTrue(world_matches(search_terms("sunset cafe"), "Sunset_Cafe-Night"))
        self.assertFalse(world_matches(search_terms("sunset rain"), "Sunset_Cafe"))

    def test_memo_is_searched_too(self):
        self.assertTrue(world_matches(search_terms("友達"), "World", "友達と行く"))
        self.assertTrue(world_matches(search_terms("alpha 友達"), "Alpha", "友達と行く"))
        self.assertFalse(world_matches(search_terms("友達"), "World", ""))


class FormatTest(unittest.TestCase):
    def test_fmt_size(self):
        self.assertEqual(fmt_size(0), "0 B")
        self.assertEqual(fmt_size(1023), "1023 B")
        self.assertEqual(fmt_size(1024), "1.0 KB")
        self.assertEqual(fmt_size(1.5 * 1024 ** 2), "1.5 MB")
        self.assertEqual(fmt_size(5 * 1024 ** 3), "5.0 GB")
        self.assertEqual(fmt_size(5 * 1024 ** 4), "5120.0 GB")  # TB 以上も GB

    def test_fmt_time(self):
        self.assertEqual(fmt_time(0), "")
        self.assertRegex(fmt_time(time.time()), re.compile(r"^\d{4}/\d{2}/\d{2} \d{2}:\d{2}$"))
        self.assertEqual(fmt_time(1e20), "")  # 範囲外でも落ちない

    def test_ellipsize_and_stem(self):
        self.assertEqual(ellipsize("abcdef", 4), "abc…")
        self.assertEqual(ellipsize("abcdefgh", 5), "abcd…")
        self.assertEqual(ellipsize("abc", 4), "abc")
        self.assertEqual(world_stem(r"C:\w\My World.vrcw"), "My World")

    def test_fav_key(self):
        self.assertEqual(fav_key(r"C:\A\B.vrcw"), fav_key("c:/a/b.VRCW"))
