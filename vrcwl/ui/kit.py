"""画面全体で共有する見た目の情報（テーマ・UIの大きさ・フォント・言語）と、部品を作る処理。"""

import base64
import io
import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk

from .. import icons
from ..constants import FONT, UI_SIZES
from ..imaging import Image, ImageTk
from ..themes import THEMES
from .graphics import (render_pill_rgba, render_round_rect, render_switch,
                       round_polygon)
from .widgets import RoundButton, RoundField, RoundSegment, ToggleSwitch


class UiKit:
    """テーマの配色 T・大きさの倍率・フォント・角丸画像のキャッシュをまとめて持ち、
    ボタンや入力欄などの部品を同じ見た目で作る。"""

    def __init__(self, root, translator, theme_id, ui_size):
        self.root = root
        self.translator = translator
        self.theme_id = theme_id
        self.T = THEMES[theme_id]
        self.ui_size = ui_size
        self.scale = UI_SIZES[ui_size]
        self._fonts = {}
        self.shape_cache = {}
        self._icon_masks = {}

    # ---- 言語 / テーマ / 大きさ -------------------------------------------
    def t(self, key, **kwargs):
        return self.translator.t(key, **kwargs)

    def set_theme(self, theme_id):
        self.theme_id = theme_id
        self.T = THEMES[theme_id]
        self.shape_cache.clear()

    def set_ui_size(self, ui_size):
        self.ui_size = ui_size
        self.scale = UI_SIZES[ui_size]
        self.shape_cache.clear()

    def px(self, n):
        return max(1, int(round(n * self.scale)))

    def font(self, size, bold=True):
        key = (size, bool(bold), self.scale)
        f = self._fonts.get(key)
        if f is None:
            f = tkfont.Font(root=self.root, family=FONT,
                            size=max(7, int(round(size * self.scale))),
                            weight="bold" if bold else "normal")
            self._fonts[key] = f
        return f

    # ---- 角丸の画像 -------------------------------------------------------
    def shape(self, w, h, r, fill, outline=None, bw=0, outer="#000000"):
        if Image is None:
            return None
        w, h = max(1, int(w)), max(1, int(h))
        key = ("rr", w, h, int(r), fill, outline, bw, outer)
        photo = self.shape_cache.get(key)
        if photo is None:
            if len(self.shape_cache) > 1500:
                self.shape_cache.clear()
            photo = ImageTk.PhotoImage(render_round_rect(w, h, r, fill, outline, bw, outer))
            self.shape_cache[key] = photo
        return photo

    def paint_round(self, canvas, w, h, r, fill, outline=None, bw=0, outer=None, tag="bg"):
        """キャンバスに角丸の背景を描く。画像への参照（保持用）を返す。"""
        photo = self.shape(w, h, r, fill, outline, bw, outer or canvas.cget("bg"))
        if photo is not None:
            canvas.create_image(0, 0, anchor="nw", image=photo, tags=tag)
            return photo
        round_polygon(canvas, 0, 0, w, h, r, fill=outline or fill, outline="", tags=tag)
        if outline and bw > 0:
            round_polygon(canvas, bw, bw, w - bw, h - bw, max(0, r - bw),
                          fill=fill, outline="", tags=tag)
        return None

    def pill_photo(self, w, h, fill):
        """角の外側が透明なピル型画像（切替ボタン群の選択表示など）。"""
        if Image is None:
            return None
        key = ("pill", w, h, fill)
        photo = self.shape_cache.get(key)
        if photo is None:
            photo = ImageTk.PhotoImage(render_pill_rgba(w, h, h // 2, fill))
            self.shape_cache[key] = photo
        return photo

    def icon_photo(self, name, size, color):
        """形データ（icons.py の <NAME>_MASK_B64）を size 四方・color で塗ったアイコン画像。
        周りは透明なので、どの背景の上にも重ねられる。Pillowが無ければ None。"""
        if Image is None:
            return None
        key = ("icon", name, size, color)
        photo = self.shape_cache.get(key)
        if photo is None:
            mask = self._icon_masks.get(name)
            if mask is None:
                data = base64.b64decode(getattr(icons, name.upper() + "_MASK_B64"))
                with Image.open(io.BytesIO(data)) as src:
                    mask = src.convert("L")
                self._icon_masks[name] = mask
            img = Image.new("RGBA", (size, size), color)
            img.putalpha(mask.resize((size, size), Image.Resampling.LANCZOS))
            photo = ImageTk.PhotoImage(img)
            self.shape_cache[key] = photo
        return photo

    def switch_photo(self, w, h, t, outer, frames):
        if Image is None:
            return None
        T = self.T
        tq = round(t * frames) / frames
        key = ("sw", w, h, tq, self.theme_id, outer)
        photo = self.shape_cache.get(key)
        if photo is None:
            photo = ImageTk.PhotoImage(render_switch(
                w, h, tq, T["BTN_HOVER"], T["ACCENT"], T["MUTED"], T["ACCENT_TEXT"], outer))
            self.shape_cache[key] = photo
        return photo

    # ---- ttk のスタイル ----------------------------------------------------
    def configure_styles(self):
        T = self.T
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure(
            "Dark.Vertical.TScrollbar",
            background=T["BTN_HOVER"], troughcolor=T["BG"], bordercolor=T["BG"],
            arrowcolor=T["BG"], lightcolor=T["BTN_HOVER"], darkcolor=T["BTN_HOVER"],
            gripcount=0, width=self.px(16),
        )
        style.map("Dark.Vertical.TScrollbar", background=[("active", T["ACCENT"])])

        def ft(size, bold):
            return (FONT, max(7, int(round(size * self.scale))), "bold" if bold else "normal")

        style.configure("Treeview", background=T["CARD"], fieldbackground=T["CARD"],
                        foreground=T["TEXT"], rowheight=self.px(32), borderwidth=0,
                        bordercolor=T["BG"], lightcolor=T["BG"], darkcolor=T["BG"],
                        font=ft(10, False))
        style.map("Treeview", background=[("selected", T["ACCENT"])],
                  foreground=[("selected", T["ACCENT_TEXT"])])
        style.configure("Treeview.Heading", background=T["PANEL"], foreground=T["TEXT"],
                        relief="flat", borderwidth=0, padding=(self.px(8), self.px(8)),
                        font=ft(10, True))
        style.map("Treeview.Heading", background=[("active", T["BTN_HOVER"])])

    # ---- 部品 ---------------------------------------------------------------
    def make_button(self, parent, text, command, kind="primary", size=11,
                    padx=22, pady=11, width_text=None):
        T = self.T
        if kind == "primary":
            fill, hover, fg, radius = T["ACCENT"], T["ACCENT_HOVER"], T["ACCENT_TEXT"], 16
        else:
            fill, hover, fg, radius = T["BTN"], T["BTN_HOVER"], T["TEXT"], None
        return RoundButton(parent, self, text, command, fill, hover, fg, radius=radius,
                           size=size, padx=padx, pady=pady, width_text=width_text)

    def make_icon_button(self, parent, text, command, icon=None):
        """丸いアイコンボタン（設定の歯車、✕ など）。icon を渡すと text の代わりに絵を描く。"""
        T = self.T
        return RoundButton(parent, self, text, command, T["BTN"], T["BTN_HOVER"], T["TEXT"],
                           size=10, padx=8, pady=8, circle=True, icon=icon)

    def make_entry(self, parent, variable, validator=None, on_commit=None, width=None,
                   commits=None):
        """角丸の入力欄。Enter/フォーカス喪失で確定。不正な値は枠を赤くして反映しない。
        commits にリストを渡すと、確定処理をそこへ追加する（閉じる時などにまとめて確定するため）。"""
        T = self.T
        field = RoundField(parent, self, variable, width_chars=width)

        def refresh(focused=False):
            valid = True if validator is None else validator(variable.get().strip())
            field.set_border(T["DANGER"] if not valid else (T["ACCENT"] if focused else T["BORDER"]))
            return valid

        def commit(focused=False):
            try:
                if not field.winfo_exists():
                    return
                valid = refresh(focused)
            except tk.TclError:
                return
            if valid and on_commit is not None:
                on_commit(variable.get().strip())

        field.entry.bind("<FocusIn>", lambda _e: refresh(True))
        field.entry.bind("<KeyRelease>", lambda _e: refresh(True))
        field.entry.bind("<FocusOut>", lambda _e: commit(False))
        field.entry.bind("<Return>", lambda _e: commit(True))
        refresh(False)
        if commits is not None:
            commits.append(commit)
        return field, commit

    def make_segment(self, parent, items, command, current=None, size=10, padx=14, pady=6,
                     equal=False):
        """切替ボタン群。current を選択した状態で作る。"""
        seg = RoundSegment(parent, self, items, command, size=size, padx=padx, pady=pady,
                           equal=equal)
        seg.select(current)
        return seg

    def make_tab_bar(self, parent, items, current, command):
        """下線で選択中を示すタブ（文字だけ。選択中は太字＋アクセント色の下線）。"""
        T = self.T
        px = self.px
        bg = parent.cget("bg")
        bar = tk.Frame(parent, bg=bg)
        row = tk.Frame(bar, bg=bg)
        row.pack(fill="x")
        tk.Frame(bar, bg=T["BORDER"], height=max(1, px(1))).pack(fill="x")  # タブ全体の下の線
        for key, text in items:
            selected = key == current
            tab = tk.Frame(row, bg=bg, cursor="hand2")
            tab.pack(side="left", padx=(0, px(6)))
            label = tk.Label(tab, text=text, bg=bg, fg=T["TEXT"] if selected else T["MUTED"],
                             font=self.font(10, True), padx=px(14), pady=px(8), cursor="hand2")
            label.pack()
            line = tk.Frame(tab, height=max(2, px(3)), cursor="hand2",
                            bg=T["ACCENT"] if selected else bg)
            line.pack(fill="x")
            if selected:
                continue

            def enter(_e, lb=label):
                lb.configure(fg=T["TEXT"])

            def leave(_e, lb=label):
                lb.configure(fg=T["MUTED"])

            for widget in (tab, label, line):
                widget.bind("<Button-1>", lambda _e, k=key: command(k))
                widget.bind("<Enter>", enter)
                widget.bind("<Leave>", leave)
        return bar

    def make_toggle(self, parent, value, command):
        """ON/OFFのトグルスイッチ（横に ON/OFF の文字を表示）。"""
        T = self.T
        bg = parent.cget("bg")
        frame = tk.Frame(parent, bg=bg)
        label = tk.Label(frame, bg=bg, font=self.font(10, True), width=4, anchor="w")

        def show(v):
            label.configure(text=self.t("res_on" if v else "res_off"),
                            fg=T["ACCENT"] if v else T["MUTED"])

        def on_change(v):
            show(v)
            command(v)

        ToggleSwitch(frame, self, value, on_change).pack(side="left")
        label.pack(side="left", padx=(self.px(10), 0))
        show(bool(value))
        return frame

    @staticmethod
    def bind_hover(card, widgets):
        """ホバー中はカードの背景を選択色（水色など）で塗る。"""
        def enter(_e):
            card.set_hover(True)

        def leave(_e):
            x, y = card.winfo_pointerxy()
            try:
                under = card.winfo_containing(x, y)
            except KeyError:
                under = None
            if under is None or not str(under).startswith(str(card)):
                card.set_hover(False)

        for w in widgets:
            w.bind("<Enter>", enter, add="+")
            w.bind("<Leave>", leave, add="+")
