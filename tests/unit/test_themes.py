"""テーマの定義と並び順。"""

import unittest

import tests.helpers  # noqa: F401  （vrcwl を読めるようにする）

from vrcwl.strings import STRINGS
from vrcwl.themes import THEME_ORDER, THEMES, is_light_theme


class ThemeTest(unittest.TestCase):
    def test_order_matches_definitions(self):
        self.assertEqual(sorted(THEME_ORDER), sorted(THEMES))
        self.assertEqual(len(THEME_ORDER), len(set(THEME_ORDER)))

    def test_light_themes_first(self):
        kinds = [is_light_theme(t) for t in THEME_ORDER]
        self.assertEqual(kinds, sorted(kinds, reverse=True), THEME_ORDER)
        self.assertTrue(kinds[0] and not kinds[-1])

    def test_same_color_names_and_labels(self):
        names = set(THEMES[THEME_ORDER[0]])
        for theme_id in THEME_ORDER:
            self.assertEqual(set(THEMES[theme_id]), names, theme_id)
            for lang in STRINGS:
                self.assertIn("theme_" + theme_id, STRINGS[lang])


if __name__ == "__main__":
    unittest.main()
