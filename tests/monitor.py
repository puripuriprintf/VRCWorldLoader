"""テストとスクリーンショットの撮影で、ウィンドウを出すモニターを固定する。

環境変数 VRCWL_TEST_MONITOR に Windows の表示番号（\\\\.\\DISPLAY2 の 2）を入れると、
そのモニターに出す。入れなければメインのモニター。

    set VRCWL_TEST_MONITOR=2        （コマンドプロンプト）
    $env:VRCWL_TEST_MONITOR = "2"   （PowerShell）
    python tests/full_check.py

座標は Tk と同じもの（同じプロセスの DPI の扱い）で調べるので、Tk() を作った後に呼ぶこと。
"""

import ctypes
import os
import re
import sys

ENV_NAME = "VRCWL_TEST_MONITOR"


def list_monitors():
    """[(表示番号, 左, 上, 幅, 高さ, メインか)]。Windows 以外や取得に失敗したときは空。"""
    if sys.platform != "win32":
        return []
    from ctypes import wintypes

    class MonitorInfoEx(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                    ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD),
                    ("szDevice", wintypes.WCHAR * 32)]

    found = []

    def callback(handle, _hdc, _rect, _data):
        info = MonitorInfoEx()
        info.cbSize = ctypes.sizeof(MonitorInfoEx)
        if ctypes.windll.user32.GetMonitorInfoW(handle, ctypes.byref(info)):
            r = info.rcMonitor
            match = re.search(r"(\d+)$", info.szDevice)
            number = int(match.group(1)) if match else len(found) + 1
            found.append((number, r.left, r.top, r.right - r.left, r.bottom - r.top,
                          bool(info.dwFlags & 1)))
        return True

    proc = ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p,
                              ctypes.POINTER(wintypes.RECT), ctypes.c_void_p)
    try:
        ctypes.windll.user32.EnumDisplayMonitors(None, None, proc(callback), 0)
    except Exception:
        return []
    return sorted(found)


_chosen = None


def chosen_monitor():
    """使うモニターの (左, 上, 幅, 高さ)。1回目に選んだ結果を表示する。"""
    global _chosen
    if _chosen is not None:
        return _chosen
    monitors = list_monitors()
    wanted = os.environ.get(ENV_NAME, "").strip()
    pick = None
    if wanted:
        pick = next((m for m in monitors if str(m[0]) == wanted), None)
        if pick is None:
            numbers = ", ".join(str(m[0]) for m in monitors) or "なし"
            print(f"[monitor] {ENV_NAME}={wanted} のモニターが無いので、メインのモニターを使います"
                  f"（使える番号: {numbers}）")
    if pick is None:
        pick = next((m for m in monitors if m[5]), None)
    if pick is None:
        _chosen = (0, 0, 1920, 1080)
        return _chosen
    _chosen = pick[1:5]
    print(f"[monitor] DISPLAY{pick[0]} に表示します（左上 {pick[1]}, {pick[2]} / {pick[3]}x{pick[4]}）")
    return _chosen


def geometry(width, height, dx=40, dy=40):
    """選んだモニターの左上から (dx, dy) ずらした位置の、Tk の geometry 文字列。"""
    left, top, _w, _h = chosen_monitor()
    return f"{width}x{height}+{left + dx}+{top + dy}"


def _apply(root, spec):
    """Windows の Tk は、まだ画面に出ていないウィンドウに渡したマイナスの位置（メインより
    左や上のモニター）を無視するので、一度出してから位置を決める。"""
    root.update()
    root.geometry(spec)
    root.update()


def place(root, width, height, dx=40, dy=40):
    _apply(root, geometry(width, height, dx, dy))


def move(root, dx=40, dy=40):
    """大きさはそのままで、選んだモニターの左上から (dx, dy) の位置へ動かす。"""
    left, top, _w, _h = chosen_monitor()
    _apply(root, f"+{left + dx}+{top + dy}")
