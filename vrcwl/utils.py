"""表示用の整形など、小さな共通処理。"""

import json
import os
import re
import subprocess
import sys
import time
import unicodedata


def fmt_time(ts):
    if not ts:
        return ""
    try:
        return time.strftime("%Y/%m/%d %H:%M", time.localtime(ts))
    except (OverflowError, OSError, ValueError):
        return ""


def fmt_size(n):
    size = float(n)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024


def fav_key(path):
    """お気に入り・最終起動日時の記録に使う、ワールドファイルの正規化したパス。"""
    return os.path.normcase(os.path.normpath(path))


def world_id_from_path(world_path):
    """ファイル名、または同じ名前の JSON（<名前>.json / <名前>.vrcw.json）から wrld_... を探す。"""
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


def ellipsize(text, max_chars):
    return text if len(text) <= max_chars else text[:max(1, max_chars - 1)] + "…"


def world_stem(path):
    """ワールドファイル名から拡張子を除いたもの（表示名）。"""
    return os.path.splitext(os.path.basename(path))[0]


def normalize_search(text):
    """検索用に文字をそろえる（全角・半角の違いと大文字・小文字の違いをなくす）。"""
    return unicodedata.normalize("NFKC", text or "").casefold()


def search_terms(query):
    """検索欄の文字を、空白（全角の空白も）で区切った語のリストにする。"""
    return normalize_search(query).split()


def world_matches(terms, name, memo=""):
    """すべての語が、ワールド名かメモのどちらかに含まれるか。語が無ければ常に True。
    （"sunset cafe" なら sunset と cafe の両方を含む Sunset_Cafe-Night が見つかる）"""
    if not terms:
        return True
    haystack = normalize_search(name) + "\n" + normalize_search(memo)
    return all(term in haystack for term in terms)


def reveal_in_explorer(path):
    """エクスプローラーでファイルを選んだ状態で開く。ファイルが無ければフォルダーを開く。
    どちらも無ければ False。"""
    path = os.path.normpath(path)
    if sys.platform != "win32":
        return False
    if os.path.isfile(path):
        # explorer は /select,"パス" の形でしか受け付けない（引数のリストにすると引用が崩れる）
        subprocess.Popen(f'explorer /select,"{path}"')
        return True
    folder = os.path.dirname(path)
    if os.path.isdir(folder):
        os.startfile(folder)
        return True
    return False
