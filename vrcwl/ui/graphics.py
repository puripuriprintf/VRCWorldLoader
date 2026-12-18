"""角丸などの画像を作る処理と、ウィジェット操作の小さな共通処理。"""

import sys
import tkinter as tk

from ..imaging import Image, ImageDraw


def lerp_color(c1, c2, t):
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


def iter_widgets(widget):
    """widget 自身と、その子孫すべて。"""
    yield widget
    for child in widget.winfo_children():
        yield from iter_widgets(child)


def is_inside(widget, container):
    """widget が container 自身か、その中にあるか（ウィジェットのパス名で判定）。"""
    w, c = str(widget), str(container)
    return w == c or w.startswith(c + ".")


def monitor_bounds(root, x, y):
    """画面座標 (x, y) があるモニター（無ければいちばん近いモニター）の (左, 上, 右, 下)。
    メインより左や上にあるモニターでは、左や上がマイナスになる。
    Windows 以外や取得に失敗したときは、メインの画面の大きさを返す。"""
    if sys.platform == "win32":
        try:
            import ctypes
            from ctypes import wintypes

            class MonitorInfo(ctypes.Structure):
                _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                            ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]

            user32 = ctypes.windll.user32
            user32.MonitorFromPoint.restype = ctypes.c_void_p
            user32.MonitorFromPoint.argtypes = [wintypes.POINT, wintypes.DWORD]
            handle = user32.MonitorFromPoint(wintypes.POINT(int(x), int(y)), 2)  # 2 = いちばん近い
            info = MonitorInfo()
            info.cbSize = ctypes.sizeof(MonitorInfo)
            if handle and user32.GetMonitorInfoW(ctypes.c_void_p(handle), ctypes.byref(info)):
                r = info.rcMonitor
                return r.left, r.top, r.right, r.bottom
        except Exception:
            pass
    return 0, 0, root.winfo_screenwidth(), root.winfo_screenheight()


def render_round_rect(w, h, r, fill, outline=None, bw=0, outer="#000000"):
    """4倍で描いて縮小し、滑らかな角丸の画像を作る。角の外側は outer で塗る。"""
    w, h = max(1, int(w)), max(1, int(h))
    S = 4
    r = max(0, min(int(r), min(w, h) // 2))
    img = Image.new("RGB", (w * S, h * S), outer)
    d = ImageDraw.Draw(img)
    box = (0, 0, w * S - 1, h * S - 1)
    if outline and bw > 0:
        d.rounded_rectangle(box, radius=r * S, fill=outline)
        inner = (bw * S, bw * S, w * S - 1 - bw * S, h * S - 1 - bw * S)
        d.rounded_rectangle(inner, radius=max(0, r - bw) * S, fill=fill)
    else:
        d.rounded_rectangle(box, radius=r * S, fill=fill)
    return img.resize((w, h), Image.Resampling.LANCZOS)


def render_pill_rgba(w, h, r, fill):
    """角の外側が透明な角丸画像（他の図形の上に重ねて使う）。"""
    w, h = max(1, int(w)), max(1, int(h))
    S = 4
    mask = Image.new("L", (w * S, h * S), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w * S - 1, h * S - 1),
                                           radius=min(int(r), min(w, h) // 2) * S, fill=255)
    img = Image.new("RGBA", (w, h), fill)
    img.putalpha(mask.resize((w, h), Image.Resampling.LANCZOS))
    return img


def render_popup_shape(w, h, r, fill, outline, bw, key):
    """透過色 key を使うポップアップ用。縁に透過色が混ざらないよう、角は2値で切り抜く。"""
    w, h = max(1, int(w)), max(1, int(h))
    S = 4
    mask = Image.new("L", (w * S, h * S), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w * S - 1, h * S - 1), radius=r * S, fill=255)
    mask = mask.resize((w, h), Image.Resampling.LANCZOS).point(lambda v: 255 if v >= 128 else 0)
    body = render_round_rect(w, h, r, fill, outline, bw, outline or fill)
    out = Image.new("RGB", (w, h), key)
    out.paste(body, (0, 0), mask)
    return out


def render_switch(w, h, t, off_track, on_track, off_knob, on_knob, outer):
    S = 4
    img = Image.new("RGB", (w * S, h * S), outer)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, w * S - 1, h * S - 1), radius=(h * S) // 2,
                        fill=lerp_color(off_track, on_track, t))
    m = max(3, h // 7)
    kd = h - 2 * m
    x0 = m + t * (w - h)
    d.ellipse((x0 * S, m * S, (x0 + kd) * S, (m + kd) * S),
              fill=lerp_color(off_knob, on_knob, t))
    return img.resize((w, h), Image.Resampling.LANCZOS)


def round_polygon(canvas, x1, y1, x2, y2, r, **kw):
    """Pillowが無い場合の簡易な角丸（ギザつきあり）。"""
    pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2,
           x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
    return canvas.create_polygon(pts, smooth=True, **kw)


def set_redraw(widget, on):
    """Windows: ウィジェット（と子）の画面描画を止める／再開して描き直す。
    止められたら True（Windows以外や失敗時は False で何もしない）。"""
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        user32 = ctypes.windll.user32
        hwnd = widget.winfo_id()
        WM_SETREDRAW = 0x000B
        user32.SendMessageW(hwnd, WM_SETREDRAW, 1 if on else 0, 0)
        if on:
            # RDW_INVALIDATE | RDW_ALLCHILDREN | RDW_UPDATENOW
            # （背景の消去はしない：新しい中身が描かれるまで前の画面を残す）
            user32.RedrawWindow(hwnd, None, None, 0x0001 | 0x0080 | 0x0100)
        return True
    except (tk.TclError, OSError, AttributeError):
        return False
