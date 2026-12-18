"""角丸のウィジェット（ボタン・入力欄・カード・トグルスイッチ・切替ボタン群）。

どれも ui（UiKit）から配色・大きさ・フォント・角丸画像を受け取って描く。
"""

import tkinter as tk

from ..imaging import HAS_PIL
from .graphics import round_polygon


class RoundButton(tk.Canvas):
    """角丸ボタン（塗り＝角丸四角、淡色＝ピル型、アイコン＝円）。"""

    def __init__(self, parent, ui, text, command, fill, hover, fg, outer=None,
                 radius=None, size=11, padx=22, pady=11, circle=False,
                 follow_outer=False, width_text=None, bold=True, icon=None):
        self._icon = icon  # "gear" = 歯車アイコンを描く（icons.py の形データ）
        outer = outer or parent.cget("bg")
        font = ui.font(size, bold)
        text = text or ""
        w = font.measure(width_text if width_text else text) + 2 * ui.px(padx)
        h = font.metrics("linespace") + 2 * ui.px(pady)
        if circle:
            w = h = max(w, h)
        super().__init__(parent, width=w, height=h, bg=outer, highlightthickness=0,
                         bd=0, cursor="hand2")
        self.ui = ui
        self.req_w, self.req_h = w, h
        self._font = font
        self._text, self._cmd = text, command
        self._fill, self._hover_fill, self._fg = fill, hover, fg
        self._outer, self._radius, self._follow = outer, radius, follow_outer
        self._hovering = False
        self._drawn = (w, h)
        self._photo = None
        self.bind("<Configure>", self._on_configure)
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<ButtonPress-1>", self._on_press)
        self.bind("<ButtonRelease-1>", self._on_release)
        self._pressed = False
        self._redraw()

    @property
    def outer(self):
        return self._outer

    def _redraw(self):
        w, h = self._drawn
        r = h // 2 if self._radius is None else min(self.ui.px(self._radius), h // 2)
        fill = self._hover_fill if self._hovering else self._fill
        self.delete("all")
        self._photo = self.ui.paint_round(self, w, h, r, fill, None, 0, self._outer)
        if self._icon:
            self._icon_photo = self.ui.icon_photo(self._icon, self.ui.px(20), self._fg)
            if self._icon_photo is not None:
                self.create_image(w // 2, h // 2, image=self._icon_photo)
                return
        self.create_text(w // 2, h // 2, text=self._text, fill=self._fg, font=self._font)

    def _on_configure(self, event):
        if (event.width, event.height) != self._drawn and event.width > 1 and event.height > 1:
            self._drawn = (event.width, event.height)
            self._redraw()

    def _on_enter(self, _e):
        self._hovering = True
        self._redraw()

    def _on_leave(self, _e):
        self._hovering = False
        self._redraw()

    def _on_press(self, _e):
        self._pressed = True

    def _on_release(self, event):
        w, h = self._drawn
        pressed, self._pressed = self._pressed, False
        if pressed and 0 <= event.x < w and 0 <= event.y < h and self._cmd is not None:
            self._cmd()

    def set_command(self, command):
        self._cmd = command

    def set_text(self, text):
        self._text = text
        self._redraw()

    def set_colors(self, fill, hover, fg):
        self._fill, self._hover_fill, self._fg = fill, hover, fg
        self._redraw()

    def set_outer(self, color):
        self._outer = color
        self.configure(bg=color)
        if self._follow:
            self._fill = color
        self._redraw()


class RoundField(tk.Canvas):
    """角丸の入力欄。"""

    def __init__(self, parent, ui, variable, width_chars=None, size=11):
        T = ui.T
        outer = parent.cget("bg")
        font = ui.font(size, False)
        pad = ui.px(14)
        h = font.metrics("linespace") + 2 * ui.px(11)
        w = (width_chars * font.measure("0") + 2 * pad) if width_chars else ui.px(240)
        super().__init__(parent, width=w, height=h, bg=outer, highlightthickness=0, bd=0)
        self.ui = ui
        self._outer, self._border, self._size, self._pad = outer, T["BORDER"], (w, h), pad
        self._photo = None
        self.entry = tk.Entry(self, textvariable=variable, bg=T["FIELD"], fg=T["TEXT"],
                              insertbackground=T["TEXT"], relief="flat", bd=0,
                              highlightthickness=0, font=font)
        self._win = self.create_window(pad, h // 2, window=self.entry, anchor="w", width=w - 2 * pad)
        self.bind("<Configure>", self._on_configure)
        self.bind("<Button-1>", lambda _e: self.entry.focus_set())
        self._redraw()

    def _on_configure(self, event):
        if (event.width, event.height) != self._size and event.width > 1:
            self._size = (event.width, event.height)
            self.itemconfigure(self._win, width=max(1, event.width - 2 * self._pad))
            self._redraw()

    def _redraw(self):
        w, h = self._size
        if min(w, h) <= 2 * self.ui.px(14):
            return  # 並べ直しの途中で一瞬だけ小さくなったとき（角丸が描けない）
        T = self.ui.T
        self.delete("bg")
        self._photo = self.ui.paint_round(self, w, h, self.ui.px(14), T["FIELD"],
                                          self._border, self.ui.px(2), self._outer)
        self.tag_lower("bg")

    def set_border(self, color):
        if color != self._border:
            self._border = color
            self._redraw()


class RoundCard(tk.Frame):
    """角丸のカード／パネル。中身は self.inner に配置する。
    背面に角丸のキャンバスを敷き、枠の大きさは中身のサイズに従う。"""

    def __init__(self, parent, ui, fill, outline=None, radius=16, pad=8, bw=1,
                 hover_fill=None, outer=None):
        outer = outer or parent.cget("bg")
        super().__init__(parent, bg=outer, bd=0, highlightthickness=0)
        self.ui = ui
        self._outer, self._fill, self._base_fill = outer, fill, fill
        self._hover_fill = hover_fill or ui.T["SEL"]
        self._outline = outline
        self._radius, self._pad = ui.px(radius), ui.px(pad)
        self._bw = ui.px(bw) if outline else 0
        self._hovering = False
        self._selected = False
        self._size = (0, 0)
        self._photo = None
        self._bgcv = tk.Canvas(self, bg=outer, highlightthickness=0, bd=0)
        self._bgcv.place(x=0, y=0, relwidth=1, relheight=1)
        self.inner = tk.Frame(self, bg=fill)
        self.inner.pack(fill="both", expand=True, padx=self._pad, pady=self._pad)
        self._bgcv.bind("<Configure>", self._on_bg)

    def _on_bg(self, event):
        if (event.width, event.height) != self._size:
            self._size = (event.width, event.height)
            self._draw()

    def prerender(self):
        """画面に出す前に、要求サイズで背景を描いておく（出した直後のちらつき防止）。
        実際の大きさが同じなら、後の <Configure> では描き直さない。"""
        size = (self.winfo_reqwidth(), self.winfo_reqheight())
        if size != self._size:
            self._size = size
            self._draw()

    def _draw(self):
        w, h = self._size
        if w <= 2 or h <= 2:
            return
        self._bgcv.delete("bg")
        if self._selected:  # 選択中は太いアクセント色の枠
            outline, bw = self.ui.T["ACCENT"], max(self._bw, self.ui.px(2))
        else:
            outline, bw = self._outline, self._bw
        self._photo = self.ui.paint_round(self._bgcv, w, h, self._radius, self._fill,
                                          outline, bw, self._outer)

    def _recolor(self, widget, old, new):
        for child in widget.winfo_children():
            if isinstance(child, RoundButton):
                if child.outer == old:
                    child.set_outer(new)
            elif isinstance(child, (tk.Frame, tk.Label)):
                try:
                    if child.cget("bg") == old:
                        child.configure(bg=new)
                except tk.TclError:
                    pass
                self._recolor(child, old, new)

    def set_hover(self, on):
        if on == self._hovering:
            return
        self._hovering = on
        self._apply_state()

    def set_selected(self, on):
        """キーボード操作やクリックで選んだカード（ホバーと同じ色＋アクセント色の枠）。"""
        if on == self._selected:
            return
        self._selected = on
        self._apply_state()

    @property
    def selected(self):
        return self._selected

    def _apply_state(self):
        old = self._fill
        self._fill = self._hover_fill if (self._hovering or self._selected) else self._base_fill
        if self._fill != old:
            self.inner.configure(bg=self._fill)
            self._recolor(self.inner, old, self._fill)
        self._draw()


class ToggleSwitch(tk.Canvas):
    """ON/OFFのトグルスイッチ（つまみがスライドする）。"""
    FRAMES = 6

    def __init__(self, parent, ui, value, command):
        outer = parent.cget("bg")
        w, h = ui.px(68), ui.px(34)
        super().__init__(parent, width=w, height=h, bg=outer, highlightthickness=0,
                         bd=0, cursor="hand2")
        self.ui = ui
        self._sw, self._sh, self._outer, self._cmd = w, h, outer, command
        self._value = bool(value)
        self._t = 1.0 if value else 0.0
        self._token = 0
        self._photo = None
        self._draw(self._t)
        self.bind("<Button-1>", self._toggle)

    def _draw(self, t):
        photo = self.ui.switch_photo(self._sw, self._sh, t, self._outer, self.FRAMES)
        self.delete("all")
        if photo is not None:
            self._photo = photo
            self.create_image(0, 0, anchor="nw", image=photo)
        else:
            T = self.ui.T
            round_polygon(self, 0, 0, self._sw, self._sh, self._sh // 2,
                          fill=T["ACCENT"] if t > 0.5 else T["BTN_HOVER"], outline="")
            m = max(3, self._sh // 7)
            x0 = m + t * (self._sw - self._sh)
            self.create_oval(x0, m, x0 + self._sh - 2 * m, self._sh - m,
                             fill=T["ACCENT_TEXT"] if t > 0.5 else T["MUTED"], outline="")

    def _toggle(self, _e=None):
        self._value = not self._value
        self._animate(1.0 if self._value else 0.0)
        self._cmd(self._value)

    def _animate(self, target):
        self._token += 1
        token, start = self._token, self._t

        def step(i):
            try:
                if token != self._token or not self.winfo_exists():
                    return
                self._t = start + (target - start) * i / self.FRAMES
                self._draw(self._t)
                if i < self.FRAMES:
                    self.after(18, lambda: step(i + 1))
            except tk.TclError:
                pass
        step(1)


class RoundSegment(tk.Canvas):
    """切替ボタン群。1枚のキャンバスに、ピル型の外枠と選択中のピルを描く。
    items は (値, 文字) か (値, 文字, アイコン名)。アイコンは文字の左に描く（Pillowが無ければ文字だけ）。"""

    def __init__(self, parent, ui, items, command, size=10, padx=16, pady=7, equal=False):
        outer = parent.cget("bg")
        font = ui.font(size, True)
        gap = ui.px(3)
        line = font.metrics("linespace")
        h = line + 2 * ui.px(pady)
        has_icon = HAS_PIL and any(len(item) > 2 and item[2] for item in items)
        self._icon_size = int(line * 1.15) if has_icon else 0
        self._icon_gap = ui.px(7) if has_icon else 0
        items = [(item[0], item[1], item[2] if has_icon and len(item) > 2 else None)
                 for item in items]
        widths = [font.measure(label) + 2 * ui.px(padx)
                  + (self._icon_size + self._icon_gap if icon else 0)
                  for _value, label, icon in items]
        if equal:  # すべてのボタンを、いちばん広いものに合わせて同じ幅にする
            widths = [max(widths)] * len(widths)
        x, self._items = gap, []
        for (value, label, icon), w in zip(items, widths):
            self._items.append((value, label, icon, x, w))
            x += w + gap
        super().__init__(parent, width=x, height=h + 2 * gap, bg=outer,
                         highlightthickness=0, bd=0, cursor="hand2")
        self.ui, self._font, self._gap, self._h = ui, font, gap, h
        self._total = (x, h + 2 * gap)
        self._cmd, self._outer = command, outer
        self._current, self._hover = None, None
        self._photos = []
        self.bind("<Motion>", self._on_motion)
        self.bind("<Leave>", self._on_leave)
        self.bind("<ButtonPress-1>", self._on_press)
        self.bind("<ButtonRelease-1>", self._on_release)
        self._pressed_value = None
        self._redraw()

    def _item_at(self, x):
        for value, _label, _icon, ix, iw in self._items:
            if ix <= x < ix + iw + self._gap:
                return value
        return None

    def _on_motion(self, event):
        value = self._item_at(event.x)
        if value != self._hover:
            self._hover = value
            self._redraw()

    def _on_leave(self, _e):
        if self._hover is not None:
            self._hover = None
            self._redraw()

    def _on_press(self, event):
        self._pressed_value = self._item_at(event.x)

    def _on_release(self, event):
        value = self._item_at(event.x)
        pressed, self._pressed_value = self._pressed_value, None
        if value is not None and value == pressed and 0 <= event.y < self._total[1]:
            self._cmd(value)

    def select(self, value):
        self._current = value
        self._redraw()

    def _redraw(self):
        T = self.ui.T
        total_w, total_h = self._total
        self.delete("all")
        self._photos = []
        bg = self.ui.paint_round(self, total_w, total_h, total_h // 2, T["BTN"], None, 0, self._outer)
        self._photos.append(bg)
        for value, label, icon, ix, iw in self._items:
            selected = value == self._current
            hover = value == self._hover and not selected
            if selected or hover:
                fill = T["ACCENT"] if selected else T["BTN_HOVER"]
                photo = self.ui.pill_photo(iw, self._h, fill)
                if photo is not None:
                    self._photos.append(photo)
                    self.create_image(ix, self._gap, anchor="nw", image=photo)
                else:
                    round_polygon(self, ix, self._gap, ix + iw, self._gap + self._h,
                                  self._h // 2, fill=fill, outline="")
            color = T["ACCENT_TEXT"] if selected else (T["TEXT"] if hover else T["MUTED"])
            cy = self._gap + self._h // 2
            photo = self.ui.icon_photo(icon, self._icon_size, color) if icon else None
            if photo is None:
                self.create_text(ix + iw // 2, cy, text=label, fill=color, font=self._font)
                continue
            # アイコン＋文字のまとまりを、ボタンの中央にそろえる
            left = ix + (iw - self._icon_size - self._icon_gap - self._font.measure(label)) // 2
            self._photos.append(photo)
            self.create_image(left, cy, anchor="w", image=photo)
            self.create_text(left + self._icon_size + self._icon_gap, cy, text=label,
                             anchor="w", fill=color, font=self._font)


def fit_text(font, text, width):
    """text が width ピクセルに収まらなければ、末尾を「…」にして収まる長さまで縮める。"""
    if width <= 0:
        return ""
    if font.measure(text) <= width:
        return text
    lo, hi = 0, len(text)
    while lo < hi:  # 「…」を付けて収まる、いちばん長い文字数を探す
        mid = (lo + hi + 1) // 2
        if font.measure(text[:mid].rstrip() + "…") <= width:
            lo = mid
        else:
            hi = mid - 1
    return text[:lo].rstrip() + "…"


class EllipsisLabel(tk.Label):
    """1行のラベル。幅に入りきらない文字は「…」で省略し、文字の長さで広がらない。

    改行は空白にして1行にまとめる。full_text に元の文字、truncated に省略したかどうか。
    """

    def __init__(self, parent, text, font, **kw):
        super().__init__(parent, text="", font=font, width=1, **kw)  # width=1: 長い文字でも広がらない
        self._font = font
        self.full_text = text or ""
        self._one_line = " ".join(self.full_text.split())
        self.truncated = False
        self._fitted_w = None
        self.bind("<Configure>", self._fit, add="+")

    def _fit(self, _event=None):
        pad = 2 * (int(self.cget("padx")) + int(self.cget("bd")) + int(self.cget("highlightthickness")))
        width = self.winfo_width() - pad
        if width == self._fitted_w:
            return
        self._fitted_w = width
        shown = fit_text(self._font, self._one_line, width)
        self.truncated = shown != self._one_line or "\n" in self.full_text.strip()
        self.configure(text=shown)
