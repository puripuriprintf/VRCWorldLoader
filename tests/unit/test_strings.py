"""画面の文言：3 言語のキーと差し込みがそろっているか、訳の引き方。"""

import re
import unittest

import tests.helpers  # noqa: F401  （vrcwl を読めるようにする）

from vrcwl import strings
from vrcwl.i18n import Translator

EN = strings.STRINGS["en"]


def placeholders(text):
    return set(re.findall(r"\{(\w+)\}", text))


class StringsTest(unittest.TestCase):
    def test_same_keys_as_english(self):
        for lang, table in strings.STRINGS.items():
            with self.subTest(lang=lang):
                self.assertEqual(sorted(set(EN) - set(table)), [], "足りないキー")
                self.assertEqual(sorted(set(table) - set(EN)), [], "余分なキー")

    def test_same_placeholders(self):
        for lang, table in strings.STRINGS.items():
            bad = [k for k in EN if k in table and placeholders(EN[k]) != placeholders(table[k])]
            self.assertEqual(bad, [], lang)

    def test_no_empty_text(self):
        for lang, table in strings.STRINGS.items():
            self.assertEqual([k for k, v in table.items() if not str(v).strip()], [], lang)

    def test_language_lists(self):
        self.assertEqual(set(strings.LANG_ORDER), set(strings.STRINGS))
        self.assertEqual(set(strings.LANG_NAMES), set(strings.STRINGS))


class TranslatorTest(unittest.TestCase):
    def test_unknown_key_is_itself(self):
        self.assertEqual(Translator("ja").t("__nokey__"), "__nokey__")

    def test_unknown_language_is_english(self):
        self.assertEqual(Translator("xx").t("memo_save"), EN["memo_save"])

    def test_format(self):
        self.assertTrue(Translator("ja").t("count", n=3).startswith("3"))
