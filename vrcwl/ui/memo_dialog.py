"""ワールドのメモを書く小さな画面（右クリック →「メモを追加…」「メモを編集…」）。"""

import tkinter as tk

from .graphics import monitor_bounds


class MemoDialog:
    """メモの入力画面。保存すると on_save(文字) を呼ぶ（空なら削除の意味）。

    複数行で書ける。Ctrl+Enter で保存、Esc でキャンセル。
    開いている間は grab で、ほかの操作を止める。
    """

    def __init__(self, ui, root, world_name, text, on_save):
        self.ui = ui
        self.root = root
        self.on_save = on_save
        T, px = ui.T, ui.px

        win = tk.Toplevel(root)
        self.win = win
        win.title(ui.t("memo_title"))
        win.configure(bg=T["BG"])
        win.resizable(False, False)
        win.transient(root)

        body = tk.Frame(win, bg=T["BG"], padx=px(20), pady=px(16))
        body.pack(fill="both", expand=True)
        tk.Label(body, text=world_name, bg=T["BG"], fg=T["TEXT"], font=ui.font(12, True),
                 anchor="w", justify="left", wraplength=px(420)).pack(fill="x")
        tk.Label(body, text=ui.t("memo_hint"), bg=T["BG"], fg=T["MUTED"],
                 font=ui.font(9, False), anchor="w").pack(fill="x", pady=(px(2), px(8)))

        self.text = tk.Text(
            body, width=48, height=6, wrap="word", undo=True,
            bg=T["FIELD"], fg=T["TEXT"], insertbackground=T["TEXT"],
            selectbackground=T["ACCENT"], selectforeground=T["ACCENT_TEXT"],
            relief="flat", bd=0, padx=px(10), pady=px(8), font=ui.font(10, False),
            highlightthickness=max(1, px(1)), highlightbackground=T["BORDER"],
            highlightcolor=T["ACCENT"])
        self.text.pack(fill="both", expand=True)
        self.text.insert("1.0", text or "")

        buttons = tk.Frame(body, bg=T["BG"])
        buttons.pack(fill="x", pady=(px(14), 0))
        ui.make_button(buttons, ui.t("memo_save"), self._save, kind="primary",
                       size=10, padx=24, pady=8).pack(side="right")
        ui.make_button(buttons, ui.t("memo_cancel"), self.close, kind="secondary",
                       size=10, padx=20, pady=8).pack(side="right", padx=(0, px(8)))

        win.bind("<Escape>", lambda _e: self.close())
        self.text.bind("<Control-Return>", self._on_ctrl_return)
        win.protocol("WM_DELETE_WINDOW", self.close)

        self._center()
        win.grab_set()
        self.text.focus_set()
        self.text.mark_set("insert", "end-1c")

    def _center(self):
        win, root = self.win, self.root
        win.update_idletasks()
        w, h = win.winfo_reqwidth(), win.winfo_reqheight()
        x = root.winfo_rootx() + (root.winfo_width() - w) // 2
        y = root.winfo_rooty() + (root.winfo_height() - h) // 3
        # アプリのあるモニターの中に収める（メインより左や上のモニターでも、そのモニターに出す）
        mon_l, mon_t, mon_r, mon_b = monitor_bounds(root, root.winfo_rootx() + root.winfo_width() // 2,
                                                    root.winfo_rooty() + root.winfo_height() // 2)
        x = max(mon_l, min(x, mon_r - w))
        y = max(mon_t, min(y, mon_b - h))
        win.geometry(f"+{x}+{y}")

    def _on_ctrl_return(self, _event):
        self._save()
        return "break"  # 改行を入れない

    def _save(self):
        value = self.text.get("1.0", "end-1c").strip()
        self.close()
        self.on_save(value)

    def close(self):
        try:
            self.win.grab_release()
            self.win.destroy()
        except tk.TclError:
            pass
