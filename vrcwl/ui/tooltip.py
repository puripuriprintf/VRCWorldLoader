"""マウスを乗せると少し遅れて出る吹き出し（メモの全文など）。"""

import tkinter as tk

from .graphics import is_inside, iter_widgets


class Tooltip:
    """アプリ全体で1つだけ使う吹き出し。

    attach(widget, text_func)   … ウィジェットに乗せたときに出す
    attach_area(area, text_func) … area とその中の部品のどこに乗せても出す
    attach_cells(tree, text_at) … 表（Treeview）のセルごとに出す
    文字が空のときは何も出さない。
    """

    DELAY_MS = 450

    def __init__(self, ui, root):
        self.ui = ui
        self.root = root
        self._win = None
        self._job = None
        self._owner = None
        self._cell = None

    # ---- 取り付け --------------------------------------------------------------
    def _hide_on_press(self, widget):
        """クリックで消す。<ButtonPress-1>（ボタン）や <Button-3>（右クリックのメニュー）が
        バインドされた部品では、より具体的なそちらだけが呼ばれ <ButtonPress> は呼ばれないため、
        左・右クリックにも個別に付ける。"""
        for sequence in ("<ButtonPress>", "<ButtonPress-1>", "<ButtonPress-3>"):
            widget.bind(sequence, lambda _e: self.hide(), add="+")

    def attach(self, widget, text_func):
        widget.bind("<Enter>", lambda _e: self._schedule(widget, text_func), add="+")
        widget.bind("<Leave>", lambda _e: self.hide(), add="+")
        self._hide_on_press(widget)
        widget.bind("<Destroy>", lambda _e: self._on_destroy(widget), add="+")

    def attach_area(self, area, text_func):
        """area（カードなど）とその中の部品のどこに乗せても、area のすぐ下に出す。
        中の部品どうしを移っても出し直さず、area の外へ出たときだけ消す。"""
        def box():
            x, y = area.winfo_rootx(), area.winfo_rooty()
            return x, y, y + area.winfo_height()

        def enter(_e):
            if self._cell is area:
                return
            self.hide()
            self._owner = self._cell = area
            self._job = self.root.after(self.DELAY_MS, lambda: self._show(text_func(), box()))

        def check_left():
            if self._cell is not area:
                return
            try:
                under = self.root.winfo_containing(*self.root.winfo_pointerxy())
            except (tk.TclError, KeyError):
                under = None
            if under is None or not is_inside(under, area):
                self.hide()

        for widget in iter_widgets(area):
            widget.bind("<Enter>", enter, add="+")
            widget.bind("<Leave>", lambda _e: self.root.after(1, check_left), add="+")
            self._hide_on_press(widget)
        area.bind("<Destroy>", lambda _e: self._on_destroy(area), add="+")

    def attach_cells(self, tree, text_at, box_at=None):
        """text_at(event) が (セルを区別するキー, 文字) を返す。キーが変わったら出し直す。
        box_at(key) が (左, 上, 下)（画面座標）を返すなら、その下に出す。"""
        def motion(event):
            key, text = text_at(event)
            if key == self._cell:
                return
            self.hide()
            self._cell = key
            if key is not None and text:
                self._owner = tree
                self._job = self.root.after(
                    self.DELAY_MS, lambda: self._show(text, box_at(key) if box_at else None))

        tree.bind("<Motion>", motion, add="+")
        tree.bind("<Leave>", lambda _e: self.hide(), add="+")
        self._hide_on_press(tree)
        tree.bind("<Destroy>", lambda _e: self._on_destroy(tree), add="+")

    # ---- 表示 / 非表示 ----------------------------------------------------------
    def _schedule(self, widget, text_func):
        self.hide()
        self._owner = widget
        self._job = self.root.after(self.DELAY_MS, lambda: self._show(text_func()))

    def _on_destroy(self, widget):
        if self._owner is widget:
            self.hide()

    def hide(self):
        if self._job is not None:
            try:
                self.root.after_cancel(self._job)
            except tk.TclError:
                pass
            self._job = None
        if self._win is not None:
            try:
                self._win.destroy()
            except tk.TclError:
                pass
            self._win = None
        self._owner = None
        self._cell = None

    def _show(self, text, box=None):
        """box = (左, 上, 下)（画面座標）なら、その下に左端をそろえて出す。
        None ならマウスの右下に出す。"""
        self._job = None
        if not text:
            return
        ui = self.ui
        T, px = ui.T, ui.px
        win = tk.Toplevel(self.root)
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        win.configure(bg=T["BORDER"])
        tk.Label(win, text=text, bg=T["PANEL"], fg=T["TEXT"], font=ui.font(13, True),
                 justify="left", anchor="w", wraplength=px(480),
                 padx=px(10), pady=px(7)).pack(padx=1, pady=1)
        win.update_idletasks()
        w, h = win.winfo_reqwidth(), win.winfo_reqheight()
        if box is not None:
            left, top, bottom = box
            x, y = left, bottom + px(4)
            above = top - h - px(4)  # 下に入りきらないときは上に出す
        else:
            left, top = self.root.winfo_pointerxy()
            x, y = left + px(12), top + px(18)
            above = top - h - px(10)
        # 画面の端からはみ出すなら内側へ寄せる（メインの画面にいるときだけ。他のモニターでは寄せない）
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        if 0 <= left < sw and x + w > sw:
            x = max(0, sw - w - px(4))
        if 0 <= top < sh and y + h > sh:
            y = max(0, above)
        win.geometry(f"+{x}+{y}")
        self._win = win
