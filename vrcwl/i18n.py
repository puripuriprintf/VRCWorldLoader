"""多言語の切り替えと、OSの言語の判定。"""

import locale
import os
import sys

from .strings import LANG_NAMES, LANG_ORDER, STRINGS

__all__ = ["LANG_NAMES", "LANG_ORDER", "STRINGS", "Translator", "detect_system_language"]


def detect_system_language():
    """OSの言語から en / ko / ja を判定（それ以外は英語）。"""
    try:
        if sys.platform == "win32":
            import ctypes
            lang_id = ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0xFF
            return {0x11: "ja", 0x12: "ko"}.get(lang_id, "en")
    except Exception:
        pass
    try:
        loc = (locale.getlocale()[0] or os.environ.get("LANG", "") or "").lower()
    except Exception:
        loc = ""
    if loc.startswith("ja"):
        return "ja"
    if loc.startswith("ko"):
        return "ko"
    return "en"


class Translator:
    """表示中の言語で文字列を引く。訳が無いキーは英語、英語にも無ければキーそのもの。"""

    def __init__(self, lang):
        self.lang = lang

    @staticmethod
    def is_supported(lang):
        return lang in STRINGS

    def t(self, key, **kwargs):
        table = STRINGS.get(self.lang, STRINGS["en"])
        text = table.get(key)
        if text is None:
            text = STRINGS["en"].get(key, key)
        return text.format(**kwargs) if kwargs else text
