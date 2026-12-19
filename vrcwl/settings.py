"""アプリの設定（ドキュメント\\VRCWorldLoader の JSON に保存）。

形式 2（1.2.0 から）：検索フォルダーを複数持てるようにし（search_dirs）、お気に入り・メモ・
最終起動日時はワールドごとの記録（worlds）にまとめた。形式 1（1.1.0 まで）の設定は、
初めて読み込んだときに一度だけ乗り換え、元のファイルは SETTINGS_BACKUP_NAME に残す。
"""

import json
import os
import re
import shutil

from .constants import (DEFAULT_GAME_EXE, RES_MODES, SETTINGS_BACKUP_NAME, SETTINGS_FORMAT,
                        SORT_KEYS, UI_SIZES, VIEW_LEVELS)
from .i18n import Translator, detect_system_language
from .records import WorldRecords
from .themes import THEMES
from .utils import fav_key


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


def clean_dirs(value):
    """検索フォルダーのリストを整える（文字列だけ・空白を除く・同じフォルダーは 1 つに）。"""
    if not isinstance(value, list):
        return []
    result, seen = [], set()
    for item in value:
        if not isinstance(item, str) or not item.strip():
            continue
        folder = os.path.normpath(item.strip())
        key = fav_key(folder)
        if key not in seen:
            seen.add(key)
            result.append(folder)
    return result


def _legacy_world_data(st):
    """形式 1 のお気に入り・メモ・最終起動日時（どれもキーは正規化したパス）。"""
    favs = st.get("favorites")
    favorites = set(f for f in favs if isinstance(f, str)) if isinstance(favs, list) else set()
    launched = st.get("last_launched")
    last_launched = (
        {k: v for k, v in launched.items()
         if isinstance(k, str) and isinstance(v, (int, float)) and not isinstance(v, bool)}
        if isinstance(launched, dict) else {}
    )
    memos = st.get("memos")
    memos = (
        {k: v for k, v in memos.items() if isinstance(k, str) and isinstance(v, str) and v.strip()}
        if isinstance(memos, dict) else {}
    )
    return favorites, memos, last_launched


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

        # 形式 1 の設定なら、ここで一度だけ形式 2 へ乗り換える（保存するまでは元のまま）
        fmt = st.get("format")
        self.migrated = bool(st) and not (isinstance(fmt, int) and fmt >= SETTINGS_FORMAT)
        self.default_search_dir = default_search_dir
        if self.migrated:
            # 前回の検索フォルダー。見つからなければ EXE/Python ファイルの場所（1.1.0 までと同じ）
            saved_dir = st.get("search_dir")
            self.search_dirs = [saved_dir if isinstance(saved_dir, str) and os.path.isdir(saved_dir)
                                else default_search_dir]
        else:
            # 見つからないフォルダーも残す（外付けのドライブを外しているときなど）
            self.search_dirs = clean_dirs(st.get("search_dirs")) or [default_search_dir]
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

        if self.migrated:
            self.worlds = WorldRecords.from_legacy(*_legacy_world_data(st))
        else:
            self.worlds = WorldRecords(st.get("worlds"))
        self.check_updates = bool(st.get("check_updates", True))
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
            "format": SETTINGS_FORMAT,
            "search_dirs": clean_dirs(self.search_dirs),
            "game_exe": self.game_exe.strip(),
            "mode": self.mode,
            "profile": self.profile,
            "sort_key": self.sort_key,
            "sort_desc": self.sort_desc,
            "view_level": self.view_level,
            "theme": self.theme,
            "language": self.language,
            "ui_size": self.ui_size,
            "worlds": self.worlds.to_dict(),
            "check_updates": bool(self.check_updates),
            "launch_args": self.launch_args.strip(),
            "resolution": self.resolution,
            "window_size": self.window_size,
        }

    @property
    def backup_path(self):
        return os.path.join(os.path.dirname(self.path), SETTINGS_BACKUP_NAME)

    def save(self):
        """保存する。失敗したときは例外（OSError）を返し、成功したら None。
        形式 1 から乗り換えた直後は、上書きする前に元のファイルを残しておく。"""
        tmp_path = self.path + ".tmp"
        try:
            if (self.migrated and os.path.isfile(self.path)
                    and not os.path.exists(self.backup_path)):
                shutil.copy2(self.path, self.backup_path)
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(self.to_dict(), f, ensure_ascii=False, indent=2)
            os.replace(tmp_path, self.path)
        except OSError as exc:
            return exc
        self.migrated = False  # 形式 2 で保存できたので、次からは乗り換えない
        return None
