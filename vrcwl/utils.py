"""表示用の整形など、小さな共通処理。"""

import os
import time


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


def ellipsize(text, max_chars):
    return text if len(text) <= max_chars else text[:max(1, max_chars - 1)] + "…"


def world_stem(path):
    """ワールドファイル名から拡張子を除いたもの（表示名）。"""
    return os.path.splitext(os.path.basename(path))[0]
