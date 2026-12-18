"""大きな候補一覧（並び替え・解像度プリセット・右クリックメニュー共通）。"""

import tkinter as tk

from ..constants import POPUP_KEY
from ..imaging import Image, ImageTk
from .graphics import monitor_bounds, render_popup_shape, round_polygon


class PopupMenu:
    """角丸の候補一覧を1つだけ開く。

    開いている間は grab でクリックを受け取り、一覧の外をクリックすると閉じる。
    閉じたあとは on_closed（設定パネルの grab を戻すなど）を呼ぶ。
    """

    def __init__(self, ui, root, on_closed=None):
        self.ui = ui
        self.root = root
        self.on_closed = on_closed
        self._top = None

    @property
    def is_open(self):
        return self._top is not None

    def close(self):
        top, self._top = self._top, None
        if top is not None:
            for action in (top.grab_release, top.destroy):
                try:
                    action()
                except tk.TclError:
                    pass
            if self.on_closed is not None:
                self.on_closed()

    def open(self, items, anchor=None, at=None, min_width=0):
        """items: [{'label', 'command', 'enabled', 'checked', 'sep'}]。角丸の大きな一覧を開く。
        anchor（ボタンなど）の下、または画面座標 at=(x, y) に出す。"""
        self.close()
        ui, root = self.ui, self.root
        T, px = ui.T, ui.px
        font = ui.font(11, False)
        row_h, sep_h = px(46), px(16)
        has_check = any("checked" in i for i in items)
        pad, check_w, text_pad = px(8), px(34 if has_check else 10), px(16)
        labels = [i["label"] for i in items if not i.get("sep")]
        width = max([font.measure(t) for t in labels] + [0]) + check_w + text_pad * 2 + pad * 2
        width = max(width, min_width)
        heights = [sep_h if i.get("sep") else row_h for i in items]
        # 開く位置があるモニターの範囲に収める（メインより左や上のモニターでも、そのモニターに出す）
        if anchor is not None:
            ox, oy = anchor.winfo_rootx(), anchor.winfo_rooty()
        else:
            ox, oy = at if at else (0, 0)
        mon_l, mon_t, mon_r, mon_b = monitor_bounds(root, ox, oy)
        height = min(sum(heights) + pad * 2, int((mon_b - mon_t) * 0.85))

        # スクロール位置の上限（最後の項目が見える先頭位置）
        room, max_start = height - pad * 2, len(items)
        for idx in range(len(items) - 1, -1, -1):
            room -= heights[idx]
            if room < 0:
                break
            max_start = idx
        max_start = min(max_start, len(items) - 1)

        if anchor is not None:
            x = ox
            y = oy + anchor.winfo_height() + px(6)
            if y + height > mon_b:
                y = max(mon_t, oy - height - px(6))
        else:
            x, y = ox, oy
            if y + height > mon_b:
                y = max(mon_t, mon_b - height - 4)
        x = max(mon_l, min(x, mon_r - width - 4))

        top = tk.Toplevel(root)
        top.withdraw()
        top.overrideredirect(True)
        try:
            top.attributes("-topmost", True)
        except tk.TclError:
            pass
        key_ok = True
        try:
            top.configure(bg=POPUP_KEY)
            top.attributes("-transparentcolor", POPUP_KEY)
        except tk.TclError:
            key_ok = False
            top.configure(bg=T["BG"])
        cv = tk.Canvas(top, width=width, height=height, highlightthickness=0, bd=0,
                       bg=POPUP_KEY if key_ok else T["BG"], cursor="hand2")
        cv.pack()
        top.geometry(f"{width}x{height}+{x}+{y}")
        self._top = top

        st = {"start": 0, "hover": None, "rows": [], "refs": []}

        def layout():
            rows, yy = [], pad
            for idx in range(st["start"], len(items)):
                if yy + heights[idx] > height - pad:
                    break
                rows.append((idx, yy, heights[idx]))
                yy += heights[idx]
            st["rows"] = rows

        def render():
            layout()
            cv.delete("all")
            refs = st["refs"] = []
            radius = px(18)
            if Image is not None:
                if key_ok:
                    bg = ImageTk.PhotoImage(render_popup_shape(
                        width, height, radius, T["CARD"], T["BORDER"], max(1, px(1)), POPUP_KEY))
                else:
                    bg = ui.shape(width, height, radius, T["CARD"], T["BORDER"],
                                  max(1, px(1)), T["BG"])
                refs.append(bg)
                cv.create_image(0, 0, anchor="nw", image=bg)
            else:
                round_polygon(cv, 0, 0, width, height, radius, fill=T["CARD"], outline=T["BORDER"])
            for idx, yy, hh in st["rows"]:
                item = items[idx]
                if item.get("sep"):
                    cv.create_line(pad * 2, yy + hh // 2, width - pad * 2, yy + hh // 2, fill=T["BORDER"])
                    continue
                enabled = item.get("enabled", True)
                active = st["hover"] == idx and enabled
                if active:
                    ph = ui.shape(width - pad * 2, hh, px(14), T["SEL"], None, 0, T["CARD"])
                    if ph is not None:
                        refs.append(ph)
                        cv.create_image(pad, yy, anchor="nw", image=ph)
                color = T["SEL_TEXT"] if active else (T["TEXT"] if enabled else T["MUTED"])
                if item.get("checked"):
                    cx, cy, k = pad + px(18), yy + hh // 2, px(6)
                    cv.create_line(cx - k, cy, cx - k // 3, cy + int(k * 0.8), cx + k, cy - int(k * 0.8),
                                   fill=T["SEL_TEXT"] if active else T["ACCENT"],
                                   width=max(2, px(2)), capstyle="round", joinstyle="round")
                cv.create_text(pad + check_w, yy + hh // 2, text=item["label"], anchor="w",
                               fill=color, font=font)
            if st["start"] > 0:
                cv.create_text(width - pad * 2, pad + px(6), text="▲", anchor="e",
                               fill=T["MUTED"], font=ui.font(8, True))
            if st["rows"] and st["rows"][-1][0] < len(items) - 1:
                cv.create_text(width - pad * 2, height - pad - px(6), text="▼", anchor="e",
                               fill=T["MUTED"], font=ui.font(8, True))

        def row_at(yy):
            for idx, ry, hh in st["rows"]:
                if ry <= yy < ry + hh and not items[idx].get("sep"):
                    return idx
            return None

        def choose(idx):
            if idx is None or not items[idx].get("enabled", True):
                return
            command = items[idx].get("command")
            self.close()
            if command:
                root.after(10, command)

        def on_motion(e):
            idx = row_at(e.y)
            if idx != st["hover"]:
                st["hover"] = idx
                render()

        def on_leave(_e):
            if st["hover"] is not None:
                st["hover"] = None
                render()

        # grab中は一覧の外（本体ウィンドウ等）のクリックも top に届くため、
        # 位置は画面座標で判定する（e.x/e.y は届いた先のウィジェット基準でずれる）
        def local_pos(e):
            try:
                return e.x_root - cv.winfo_rootx(), e.y_root - cv.winfo_rooty()
            except tk.TclError:
                return -1, -1

        def outside(e):
            lx, ly = local_pos(e)
            return lx < 0 or ly < 0 or lx >= width or ly >= height

        def on_press(e):
            st["pressed"] = not outside(e)
            if not st["pressed"]:
                self.close()  # 一覧の外をクリックしたら閉じる

        def on_release(e):
            if not st.get("pressed"):
                return  # 一覧を開いたクリックの離し等、一覧内で押されていない離しは無視
            st["pressed"] = False
            idx = None if outside(e) else row_at(local_pos(e)[1])
            if idx is None or not items[idx].get("enabled", True):
                self.close()  # 項目の選択以外（外側・余白・区切り線・無効な項目）は閉じる
            else:
                choose(idx)

        def on_wheel(e):
            st["start"] = max(0, min(max_start, st["start"] + (-1 if e.delta > 0 else 1)))
            render()

        def move(step):
            enabled_idx = [i for i, it in enumerate(items)
                           if not it.get("sep") and it.get("enabled", True)]
            if not enabled_idx:
                return
            cur = st["hover"]
            if cur is None or cur not in enabled_idx:
                nxt = enabled_idx[0] if step > 0 else enabled_idx[-1]
            else:
                nxt = enabled_idx[max(0, min(len(enabled_idx) - 1, enabled_idx.index(cur) + step))]
            st["hover"] = nxt
            if nxt < st["start"]:
                st["start"] = nxt
            while st["rows"] and nxt > st["rows"][-1][0] and st["start"] < max_start:
                st["start"] += 1
                layout()
            render()

        cv.bind("<Motion>", on_motion)
        cv.bind("<Leave>", on_leave)
        # top に付ける：cv 上のクリックも（bindtags 経由で）top に届き、
        # grab によって一覧の外のクリックも top へ送られてくる
        for press in ("<ButtonPress-1>", "<ButtonPress-2>", "<ButtonPress-3>"):
            top.bind(press, on_press)
        top.bind("<ButtonRelease-1>", on_release)
        cv.bind("<MouseWheel>", on_wheel)
        for widget in (top, cv):
            widget.bind("<Escape>", lambda _e: self.close())
            widget.bind("<Up>", lambda _e: move(-1))
            widget.bind("<Down>", lambda _e: move(1))
            widget.bind("<Return>", lambda _e: choose(st["hover"]))

        render()
        top.deiconify()
        top.lift()
        try:
            top.focus_force()
            top.grab_set()
        except tk.TclError:
            pass

        def watch_focus():
            def on_focus_out(_e):
                def check():
                    if self._top is top:
                        try:
                            if top.focus_displayof() is None:
                                self.close()
                        except tk.TclError:
                            self.close()
                root.after(120, check)
            if self._top is top:
                top.bind("<FocusOut>", on_focus_out)
        root.after(300, watch_focus)
