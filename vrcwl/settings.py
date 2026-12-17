"""アプリの設定（ドキュメント\\VRCWorldLoader の JSON に保存）。"""

import json
import os
import re

from .constants import DEFAULT_GAME_EXE, RES_MODES, SORT_KEYS, UI_SIZES, VIEW_LEVELS
from .i18n import Translator, detect_system_language
from .themes import THEMES


def default_res_config():
    """起動モード（VR / デスクトップ）ごとの解像度設定の初期値。"""
    return dict(enabled=False, fullscreen=False, width=0, height=0,
                monitor=0, pos_x=None, pos_y=None)


def _clean_int(value, default, lo, hi):
    if isinstance(value, bool) or not isinstance(value, int):
        return default
    return value if lo <= value <= hi else default


def sanitize_res_config(data):
    cfg = default_res_config()
    if not isinstance(data, dict):
        return cfg
    cfg["enabled"] = bool(data.get("enabled", False))
    cfg["fullscreen"] = bool(data.get("fullscreen", False))
    cfg["width"] = _clean_int(data.get("width"), 0, 0, 16384)
    cfg["height"] = _clean_int(data.get("height"), 0, 0, 16384)
    cfg["monitor"] = _clean_int(data.get("monitor"), 0, -1, 64)
    cfg["pos_x"] = _clean_int(data.get("pos_x"), None, -100000, 100000)
    cfg["pos_y"] = _clean_int(data.get("pos_y"), None, -100000, 100000)
    return cfg


class AppSettings:
    """保存される設定の一式。読み込み時に不正な値は初期値に置き換える。"""

    def __init__(self, path, default_search_dir):
        self.path = path
        st = self._read()

        theme = st.get("theme")
        self.theme = theme if theme in THEMES else "material_light"
        lang = st.get("language")
        self.language = lang if Translator.is_supported(lang) else detect_system_language()
        ui_saved = st.get("ui_size")
        self.ui_size = ui_saved if ui_saved in UI_SIZES else "standard"

        size = st.get("window_size")
        self.window_size = (size if isinstance(size, str) and re.fullmatch(r"\d+x\d+", size)
                            else "1200x800")

        # 前回の検索フォルダー。未設定ならEXE/Pythonファイルの場所。
        saved_dir = st.get("search_dir")
        self.search_dir = (saved_dir if isinstance(saved_dir, str) and os.path.isdir(saved_dir)
                           else default_search_dir)
        exe = st.get("game_exe")
        self.game_exe = exe if isinstance(exe, str) and exe else DEFAULT_GAME_EXE
        args_saved = st.get("launch_args")
        self.launch_args = args_saved if isinstance(args_saved, str) else ""

        mode = st.get("mode")
        self.mode = mode if mode in ("vr", "desktop") else "vr"
        prof = st.get("profile")
        self.profile = (prof if isinstance(prof, int) and not isinstance(prof, bool) and 0 <= prof <= 5
                        else 0)

        sort_key = st.get("sort_key")
        self.sort_key = sort_key if sort_key in SORT_KEYS else "name"
        self.sort_desc = bool(st.get("sort_desc", False))
        level = st.get("view_level")
        self.view_level = level if isinstance(level, int) and 0 <= level < len(VIEW_LEVELS) else 1

        favs = st.get("favorites")
        self.favorites = set(f for f in favs if isinstance(f, str)) if isinstance(favs, list) else set()
        launched = st.get("last_launched")
        self.last_launched = (
            {k: v for k, v in launched.items() if isinstance(k, str) and isinstance(v, (int, float))}
            if isinstance(launched, dict) else {}
        )
        memos = st.get("memos")  # ワールドごとのメモ（キーはお気に入りと同じ正規化したパス）
        self.memos = (
            {k: v for k, v in memos.items() if isinstance(k, str) and isinstance(v, str) and v.strip()}
            if isinstance(memos, dict) else {}
        )
        res_saved = st.get("resolution") if isinstance(st.get("resolution"), dict) else {}
        self.resolution = {m: sanitize_res_config(res_saved.get(m)) for m in RES_MODES}

    def _read(self):
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                data = json.load(f)
            return data if isinstance(data, dict) else {}
        except (OSError, json.JSONDecodeError):
            return {}

    def to_dict(self):
        return {
            "search_dir": self.search_dir.strip(),
            "game_exe": self.game_exe.strip(),
            "mode": self.mode,
            "profile": self.profile,
            "sort_key": self.sort_key,
            "sort_desc": self.sort_desc,
            "view_level": self.view_level,
            "theme": self.theme,
            "language": self.language,
            "ui_size": self.ui_size,
            "favorites": sorted(self.favorites),
            "last_launched": self.last_launched,
            "memos": self.memos,
            "launch_args": self.launch_args.strip(),
            "resolution": self.resolution,
            "window_size": self.window_size,
        }

    def save(self):
        """保存する。失敗したときは例外（OSError）を返し、成功したら None。"""
        tmp_path = self.path + ".tmp"
        try:
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(self.to_dict(), f, ensure_ascii=False, indent=2)
            os.replace(tmp_path, self.path)
        except OSError as exc:
            return exc
        return None
