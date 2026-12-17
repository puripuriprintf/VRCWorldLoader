"""マウスを乗せると少し遅れて出る吹き出し（メモの全文など）。"""

import tkinter as tk


class Tooltip:
    """アプリ全体で1つだけ使う吹き出し。

    attach(widget, text_func)   … ウィジェットに乗せたときに出す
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
    def attach(self, widget, text_func):
        widget.bind("<Enter>", lambda _e: self._schedule(widget, text_func), add="+")
        widget.bind("<Leave>", lambda _e: self.hide(), add="+")
        widget.bind("<ButtonPress>", lambda _e: self.hide(), add="+")
        widget.bind("<Destroy>", lambda _e: self._on_destroy(widget), add="+")

    def attach_cells(self, tree, text_at):
        """text_at(event) が (セルを区別するキー, 文字) を返す。キーが変わったら出し直す。"""
        def motion(event):
            key, text = text_at(event)
            if key == self._cell:
                return
            self.hide()
            self._cell = key
            if key is not None and text:
                self._owner = tree
                self._job = self.root.after(self.DELAY_MS, lambda: self._show(text))

        tree.bind("<Motion>", motion, add="+")
        tree.bind("<Leave>", lambda _e: self.hide(), add="+")
        tree.bind("<ButtonPress>", lambda _e: self.hide(), add="+")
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

    def _show(self, text):
        self._job = None
        if not text:
            return
        ui = self.ui
        T, px = ui.T, ui.px
        win = tk.Toplevel(self.root)
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        win.configure(bg=T["BORDER"])
        tk.Label(win, text=text, bg=T["PANEL"], fg=T["TEXT"], font=ui.font(9, False),
                 justify="left", anchor="w", wraplength=px(360),
                 padx=px(10), pady=px(7)).pack(padx=1, pady=1)
        win.update_idletasks()
        w, h = win.winfo_reqwidth(), win.winfo_reqheight()
        pointer_x, pointer_y = self.root.winfo_pointerxy()
        x, y = pointer_x + px(12), pointer_y + px(18)
        # 画面の端からはみ出すなら内側へ寄せる（メインの画面にいるときだけ。他のモニターでは寄せない）
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        if 0 <= pointer_x < sw and x + w > sw:
            x = max(0, sw - w - px(4))
        if 0 <= pointer_y < sh and y + h > sh:
            y = max(0, pointer_y - h - px(10))
        win.geometry(f"+{x}+{y}")
        self._win = win
