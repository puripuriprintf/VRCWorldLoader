"""設定パネル（右上の歯車ボタンでウィンドウの右側に出るパネル）。変更は即時に自動保存。"""

import os
import re
import tkinter as tk
from tkinter import filedialog, ttk

from ..constants import RES_MODES, RESOLUTION_PRESETS, SETTINGS_TABS, UI_SIZE_ORDER
from ..i18n import LANG_NAMES, LANG_ORDER
from ..themes import THEME_ORDER, THEMES, is_light_theme
from .graphics import is_inside, iter_widgets, set_redraw
from .widgets import RoundCard


class SettingsPanel:
    """右から出てくる設定パネル。

    開いている間は grab で他の操作を止め、パネルの外をクリックすると閉じる。
    タブを切り替えても幅が変わらないよう、開くときに全タブの幅を測って固定する。
    """

    def __init__(self, app):
        self.app = app
        self.ui = app.ui
        self.root = app.root
        self.win = None            # 開いているパネルの Frame（閉じていれば None）
        self.tab = "general"
        self.res_mode_view = "vr"  # 解像度タブで表示中の起動モード
        self.commits = []          # 入力欄の確定処理（閉じる・タブ切替の前にまとめて実行）
        self._canvas = None
        self._fits = True          # 中身がパネルの高さに収まっている（スクロール不要）か
        self._width = 1
        self._measured_w = 1
        self._content_w = 1        # 中身の基準の幅（説明文の折り返しなど）
        self.folder_remove_buttons = []
        self.update_button = None    # 「更新して再起動」などのボタン（一般タブ。新しい版があるときだけ）
        self.check_button = None     # 「今すぐ確認」のボタン（いつも出す）
        self.update_label = None     # 確かめた結果など（今のバージョンの下）
        self.version_label = None    # 今のバージョン（いつも出す）

    # ---- 開く / 閉じる ------------------------------------------------------
    @property
    def is_open(self):
        return self.win is not None

    def toggle(self):
        if self.win is not None:
            self.close()
        else:
            self.open()

    def open(self):
        if self.win is not None and self.win.winfo_exists():
            return
        self.app.popup.close()
        win = tk.Frame(self.root, bg=self.ui.T["BORDER"], padx=0, pady=0)
        self.win = win
        self.tab = "general"
        self.res_mode_view = self.app.settings.mode
        win.bind("<ButtonPress>", self._on_press)
        self.root.bind("<Escape>", lambda _e: self.close())
        self._measure_width()
        self._build()
        self._place(win, self._current_width())  # すぐに出す（横から動かすアニメーションはしない）
        try:
            win.grab_set()
        except tk.TclError:
            pass

    def close(self):
        self.run_commits()
        self.app.popup.close()
        win = self.win
        self.win = None
        self._canvas = None
        self.commits = []
        try:
            self.root.unbind("<Escape>")
        except tk.TclError:
            pass
        if win is not None:
            try:
                win.grab_release()
            except tk.TclError:
                pass
            try:
                win.destroy()  # すぐに消す
            except tk.TclError:
                pass

    def run_commits(self):
        for commit in list(self.commits):
            try:
                commit()
            except tk.TclError:
                pass

    def regrab(self):
        """候補一覧を閉じたあと、パネルの grab を戻す。"""
        if self.win is not None:
            try:
                self.win.grab_set()
            except tk.TclError:
                pass

    def rebuild(self):
        """テーマ・言語・UIの大きさが変わったとき：幅を測り直して作り直し、画面の一番上へ。"""
        if self.win is None or not self.win.winfo_exists():
            return
        self._measure_width()  # 言語・UIの大きさで幅が変わるので測り直す
        self._build()
        self._place(self.win, self._current_width())  # 作り直した画面の上へ

    def on_mousewheel(self, event):
        """開いている間のホイール。パネルの上でだけスクロールする。"""
        try:
            widget = self.root.winfo_containing(event.x_root, event.y_root)
        except KeyError:
            widget = None
        inside = widget is not None and is_inside(widget, self.win)
        if inside and self._canvas is not None and not self._fits:
            self._canvas.yview_scroll(int(-1 * (event.delta / 120)) * 2, "units")

    # ---- 幅・位置 --------------------------------------------
    def _measure_width(self):
        """全タブを一度ずつ組み立てて一番広いタブの幅を測り、パネルの幅として固定する
        （タブを切り替えても幅が変わらないように）。"""
        current, widest = self.tab, 1
        for tab in SETTINGS_TABS:
            self.tab = tab
            self._build(measure=True)  # 画面には出さずに測る
            widest = max(widest, self._measured_w)
        self.tab = current
        self._width = widest

    def _current_width(self):
        """パネルの幅（全タブで共通。ウィンドウより広くはしない）。"""
        return max(1, min(self._width, self.root.winfo_width()))

    def _place(self, win, width):
        """ウィンドウの右端に、高さいっぱいで出す。"""
        win.place(in_=self.root, relx=1.0, x=0, y=0, anchor="ne", width=width, relheight=1.0)
        win.lift()

    def _on_press(self, event):
        """grab中にパネルへ届いたクリック。パネルの外なら閉じる。"""
        win = self.win
        if win is None:
            return None
        try:
            x0, y0 = win.winfo_rootx(), win.winfo_rooty()
            inside = (x0 <= event.x_root < x0 + win.winfo_width()
                      and y0 <= event.y_root < y0 + win.winfo_height())
        except tk.TclError:
            inside = False
        if not inside:
            self.close()
            return "break"
        return None

    # ---- タブ ----------------------------------------------------------------
    def _refresh(self):
        def run():
            if self.win is not None and self.win.winfo_exists():
                self._build()
        self.root.after(10, run)

    def _set_tab(self, tab):
        if tab == self.tab:
            return
        self.run_commits()
        self.tab = tab
        self._refresh()

    def _set_res_mode(self, mode):
        if mode == self.res_mode_view:
            return
        self.run_commits()
        self.res_mode_view = mode
        self._refresh()

    # ---- 組み立て ------------------------------------------------------------
    def _build(self, measure=False):
        """中身を組み立てる。measure=True: 幅を測るためだけに組み立てる（画面には出さない）。"""
        win = self.win
        ui = self.ui
        T, px = ui.T, ui.px
        self.app.popup.close()
        # 古い中身は、新しい中身を組み立て終えてから入れ替えで消す（作り直し中のちらつき防止）
        old_children = [] if measure else list(win.winfo_children())
        self.commits = []
        win.configure(bg=T["BORDER"])  # 左端の1pxの線になる
        if self.tab not in SETTINGS_TABS:
            self.tab = "general"

        # パネルの高さに収まらないときはスクロールできるようにする
        border = max(1, px(1))
        outer = tk.Frame(win, bg=T["BG"])
        canvas = tk.Canvas(outer, bg=T["BG"], highlightthickness=0, bd=0,
                           yscrollincrement=px(30))
        scroll = ttk.Scrollbar(outer, orient="vertical", command=canvas.yview,
                               style="Dark.Vertical.TScrollbar")
        canvas.configure(yscrollcommand=scroll.set)
        body = tk.Frame(canvas, bg=T["BG"], padx=px(24), pady=px(18))
        body_item = canvas.create_window((0, 0), window=body, anchor="nw")

        self._content_w = max(px(460), min(px(640), self.root.winfo_width() - px(160)))
        tk.Frame(body, width=self._content_w, height=0, bg=T["BG"]).pack()
        head = tk.Frame(body, bg=T["BG"])
        head.pack(fill="x")
        tk.Label(head, text=ui.t("settings_title"), bg=T["BG"], fg=T["TEXT"],
                 font=ui.font(16, True)).pack(side="left")
        ui.make_icon_button(head, "✕", self.close).pack(side="right")

        ui.make_tab_bar(body, [(key, ui.t("tab_" + key)) for key in SETTINGS_TABS],
                        self.tab, self._set_tab).pack(fill="x", pady=(px(12), 0))

        {"general": self._tab_general,
         "resolution": self._tab_resolution,
         "appearance": self._tab_appearance}[self.tab](body)

        # まだ画面に出していない状態で大きさを確定させる（表示中の古い中身はそのまま）
        win.update_idletasks()
        req_w, req_h = body.winfo_reqwidth(), body.winfo_reqheight()
        scroll_w = scroll.winfo_reqwidth()
        if measure:
            self._measured_w = req_w + scroll_w + border
            outer.destroy()
            return

        # 最初から最終的な大きさで並べる（後から広がって見えるのを防ぐ）
        panel_w = self._current_width() - border
        panel_h = max(1, self.root.winfo_height())
        fits = req_h <= panel_h
        view_w = max(req_w, panel_w - (0 if fits else scroll_w))
        canvas.configure(width=view_w, height=1,
                         scrollregion=(0, 0, req_w, max(req_h, panel_h)))
        canvas.itemconfigure(body_item, width=view_w)
        if not fits:
            scroll.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        self._fits = fits
        self._canvas = canvas
        for widget in iter_widgets(body):  # 角丸カード（テーマの見本など）の背景を先に描く
            if isinstance(widget, RoundCard):
                widget.prerender()

        # 入れ替え：新しい中身を出して、古い中身を消す。
        # Windowsでは入れ替えの間パネルの描画を止め、終わってからまとめて描き直す
        # （止めないと、古い中身を消してから新しい中身を描き終えるまでの間が見えてちらつく）
        frozen = bool(old_children) and set_redraw(win, False)
        try:
            outer.pack(fill="both", expand=True, padx=(border, 0))
            for child in old_children:
                try:
                    child.destroy()
                except tk.TclError:
                    pass
            if frozen:
                win.update_idletasks()
        finally:
            if frozen:
                set_redraw(win, True)

        # パネルの高さに内容が収まるときはスクロールバーを隠し、余白へスクロールさせない。
        # 中身はパネルの幅いっぱいに広げる（タブごとの幅の違いで右端がずれないように）
        def on_resize(event):
            if event.height <= 1:
                return
            canvas.itemconfigure(body_item, width=max(event.width, req_w))
            fits_now = req_h <= event.height
            canvas.configure(scrollregion=(0, 0, req_w, max(req_h, event.height)))
            if fits_now:
                canvas.yview_moveto(0)
                if scroll.winfo_ismapped():
                    scroll.pack_forget()
            elif not scroll.winfo_ismapped():
                scroll.pack(side="right", fill="y", before=canvas)
            self._fits = fits_now

        canvas.bind("<Configure>", on_resize)

        # 中身の作り直し（タブ切替など）で幅が変わったら、表示中のパネルの幅も合わせる
        if win.winfo_ismapped():
            self._place(win, self._current_width())

    def _heading(self, body, title, hint):
        ui = self.ui
        T = ui.T
        tk.Label(body, text=title, bg=T["BG"], fg=T["TEXT"],
                 font=ui.font(10, True)).pack(anchor="w", pady=(ui.px(14), 0))
        tk.Label(body, text=hint, bg=T["BG"], fg=T["MUTED"], font=ui.font(8, False),
                 wraplength=self._content_w - ui.px(50), justify="left").pack(
            anchor="w", pady=(0, ui.px(5)))

    def _entry(self, parent, variable, validator=None, on_commit=None, width=None):
        return self.ui.make_entry(parent, variable, validator=validator, on_commit=on_commit,
                                  width=width, commits=self.commits)

    # ---- 一般タブ ------------------------------------------------------------
    def _tab_general(self, body):
        app, ui = self.app, self.ui
        settings = app.settings
        T, px = ui.T, ui.px

        self._heading(body, ui.t("folder_title"), ui.t("folder_hint"))
        self._folder_list(body)

        def exe_valid(value):
            return os.path.isfile(value.strip().strip('"'))

        def commit_exe(new_exe):
            new_exe = new_exe.strip('"')
            if new_exe != settings.game_exe.strip():
                settings.game_exe = new_exe
                app.save_settings()

        exe_var = tk.StringVar(value=settings.game_exe)
        self._heading(body, ui.t("exe_title"), ui.t("exe_hint"))
        exe_row = tk.Frame(body, bg=T["BG"])
        exe_row.pack(fill="x")
        exe_field, exe_commit = self._entry(exe_row, exe_var, validator=exe_valid,
                                            on_commit=commit_exe)
        exe_field.pack(side="left", fill="x", expand=True)

        def browse_exe():
            path = filedialog.askopenfilename(
                parent=self.root, title=ui.t("dlg_select_exe"),
                filetypes=[(ui.t("filetype_exe"), "VRChat.exe"), (ui.t("filetype_all"), "*.*")])
            if path:
                exe_var.set(path)
                exe_commit(True)

        ui.make_button(exe_row, ui.t("browse"), browse_exe, kind="secondary",
                       size=10, padx=18, pady=10).pack(side="left", padx=(px(10), 0))

        # 起動引数（VRChat.exe欄の直下）
        def commit_args(text):
            if text != settings.launch_args.strip():
                settings.launch_args = text
                app.save_settings()

        args_var = tk.StringVar(value=settings.launch_args)
        self._heading(body, ui.t("args_title"), ui.t("args_hint"))
        args_field, _args_commit = self._entry(body, args_var, on_commit=commit_args)
        args_field.pack(fill="x")

        # 更新のお知らせ（起動したときに GitHub で新しいバージョンを確かめる）
        def set_check_updates(value):
            settings.check_updates = bool(value)
            app.save_settings()

        self._heading(body, ui.t("updates_title"), ui.t("updates_hint"))
        ui.make_toggle(body, settings.check_updates, set_check_updates).pack(anchor="w")
        self._update_row(body)

    def _update_row(self, body):
        """今のバージョン・新しい版の有無と、「更新して再起動」「今すぐ確認」のボタン。"""
        app, ui = self.app, self.ui
        T, px = ui.T, ui.px
        row = tk.Frame(body, bg=T["BG"])
        row.pack(fill="x", pady=(px(10), 0))
        info, phase = app.update_info, app.update_phase
        self.update_button = None
        if info is not None:  # 新しい版があるときだけ（ダウンロード中に押しても二重には始めない）
            if app.can_self_update():
                self.update_button = ui.make_button(
                    row, ui.t("update_install", version=info.version), app.start_self_update,
                    size=10, padx=18, pady=10)
            else:
                self.update_button = ui.make_button(
                    row, ui.t("update_open_page"), app.open_update_page, kind="secondary",
                    size=10, padx=18, pady=10)
            self.update_button.pack(side="left", padx=(0, px(10)))
        # 「今すぐ確認」はいつも出しておく（確かめている間に押しても二重には確かめない）
        self.check_button = ui.make_button(row, ui.t("update_check_now"),
                                           lambda: app.check_for_updates(manual=True),
                                           kind="secondary", size=10, padx=18, pady=10)
        self.check_button.pack(side="left", padx=(0, px(12)))
        texts = tk.Frame(row, bg=T["BG"])
        texts.pack(side="left", fill="x", expand=True)
        wrap = max(px(120), self._content_w - px(260))
        # 今のバージョンはいつも出す。その下に、確かめた結果やダウンロードの進み具合
        self.version_label = tk.Label(texts, text=app.update_version_text(), bg=T["BG"], fg=T["TEXT"],
                                      font=ui.font(9, False), justify="left", anchor="w",
                                      wraplength=wrap)
        self.version_label.pack(fill="x")
        self.update_label = tk.Label(texts, text=app.update_text(), bg=T["BG"],
                                     fg=T["DANGER"] if phase == "error" else T["MUTED"],
                                     font=ui.font(9, False), justify="left", anchor="w",
                                     wraplength=wrap)
        self.update_label.pack(fill="x")

    def set_update_text(self, text, error=False):
        """確かめている間・ダウンロードの進み具合など、文字だけ変える（パネルは作り直さない）。"""
        label = self.update_label
        if self.win is None or label is None:
            return
        try:
            label.configure(text=text, fg=self.ui.T["DANGER"] if error else self.ui.T["MUTED"])
        except tk.TclError:
            pass

    def _folder_list(self, body):
        """検索フォルダーの一覧（1 行に 1 つ。✕ で外す）と「フォルダーを追加」ボタン。"""
        app, ui = self.app, self.ui
        T, px = ui.T, ui.px
        dirs = list(app.settings.search_dirs)
        self.folder_remove_buttons = []  # フォルダーを外すボタン（一覧の順）
        box = tk.Frame(body, bg=T["BG"])
        box.pack(fill="x")
        for folder in dirs:
            row = tk.Frame(box, bg=T["BG"])
            row.pack(fill="x", pady=(0, px(6)))
            missing = not os.path.isdir(folder)
            if len(dirs) > 1:  # 最後の 1 つは外せない
                remove = ui.make_icon_button(row, "✕", lambda f=folder: app.remove_search_dir(f))
                remove.pack(side="right", padx=(px(10), 0))
                self.folder_remove_buttons.append(remove)
                app.tooltip.attach(remove, lambda: ui.t("folder_remove"))
            text = folder + ("  " + ui.t("folder_not_found") if missing else "")
            # 入力欄と同じ角丸の枠（見つからないフォルダーは赤い枠と文字）
            card = RoundCard(row, ui, fill=T["FIELD"], radius=14, pad=8, bw=1,
                             outline=T["DANGER"] if missing else T["BORDER"], outer=T["BG"])
            card.pack(side="left", fill="x", expand=True)
            tk.Label(card.inner, text=text, bg=T["FIELD"],
                     fg=T["DANGER"] if missing else T["TEXT"], font=ui.font(10, False),
                     anchor="w", justify="left", padx=px(4), pady=px(1),
                     wraplength=max(px(120), self._content_w - px(130))).pack(fill="x")

        def add_folder():
            folder = filedialog.askdirectory(parent=self.root, title=ui.t("dlg_select_folder"))
            if folder:
                app.add_search_dir(folder)

        ui.make_button(body, ui.t("folder_add"), add_folder, kind="secondary",
                       size=10, padx=18, pady=10).pack(anchor="w", pady=(px(2), 0))

    def refresh_general(self):
        """検索フォルダーが変わったとき、開いている「一般」タブを作り直す。"""
        if self.win is not None and self.tab == "general":
            self.run_commits()
            self._refresh()

    # ---- 解像度タブ ----------------------------------------------------------
    def _tab_resolution(self, body):
        app, ui = self.app, self.ui
        T, px = ui.T, ui.px
        mode = self.res_mode_view if self.res_mode_view in RES_MODES else "vr"
        cfg = app.settings.resolution[mode]

        tk.Label(body, text=ui.t("res_note"), bg=T["BG"], fg=T["MUTED"],
                 font=ui.font(8, False), wraplength=self._content_w - px(50), justify="left").pack(
            anchor="w", pady=(px(12), 0))

        mode_items = [(m, ("● " if m == app.settings.mode else "") + ui.t("res_mode_" + m))
                      for m in RES_MODES]
        ui.make_segment(body, mode_items, self._set_res_mode, current=mode,
                        size=10, padx=20, pady=9, equal=True).pack(anchor="w", pady=(px(12), px(2)))
        tk.Label(body, text=ui.t("res_current_hint"), bg=T["BG"], fg=T["MUTED"],
                 font=ui.font(8, False)).pack(anchor="w", pady=(0, px(6)))

        grid = tk.Frame(body, bg=T["BG"])
        grid.pack(fill="x", pady=(px(4), 0))

        def label(row, key):
            tk.Label(grid, text=ui.t(key), bg=T["BG"], fg=T["TEXT"],
                     font=ui.font(10, True)).grid(row=row, column=0, sticky="w",
                                                  padx=(0, px(18)), pady=px(9))

        def hint(parent, key):
            return tk.Label(parent, text=ui.t(key), bg=T["BG"], fg=T["MUTED"],
                            font=ui.font(8, False))

        def set_flag(field):
            def apply(value):
                cfg[field] = value
                app.save_settings()
            return apply

        def field_entry(parent, field, lo, hi, width, blank):
            value = cfg[field]
            var = tk.StringVar(value="" if value is None else str(value))

            def valid(text):
                return text == "" or (re.fullmatch(r"-?\d+", text) is not None
                                      and lo <= int(text) <= hi)

            def commit_value(text):
                new = blank if text == "" else int(text)
                if cfg[field] != new:
                    cfg[field] = new
                    app.save_settings()

            wrap, commit = self._entry(parent, var, validator=valid,
                                       on_commit=commit_value, width=width)
            return wrap, var, commit

        # 起動時に解像度を指定する（トグルスイッチ）
        label(0, "res_enable")
        ui.make_toggle(grid, cfg["enabled"], set_flag("enabled")).grid(
            row=0, column=1, sticky="w", pady=px(4))

        # フルスクリーン（トグルスイッチ）
        label(1, "res_fullscreen")
        ui.make_toggle(grid, cfg["fullscreen"], set_flag("fullscreen")).grid(
            row=1, column=1, sticky="w", pady=px(4))

        # 解像度（幅 x 高さ）＋プリセット（大きな候補一覧）
        label(2, "res_resolution")
        res_row = tk.Frame(grid, bg=T["BG"])
        res_row.grid(row=2, column=1, sticky="w")
        w_wrap, w_var, w_commit = field_entry(res_row, "width", 0, 16384, 7, 0)
        w_wrap.pack(side="left")
        tk.Label(res_row, text="x", bg=T["BG"], fg=T["MUTED"],
                 font=ui.font(10, True)).pack(side="left", padx=px(8))
        h_wrap, h_var, h_commit = field_entry(res_row, "height", 0, 16384, 7, 0)
        h_wrap.pack(side="left")
        hint(res_row, "res_resolution_hint").pack(side="left", padx=(px(8), px(12)))

        preset_labels = [f"{name} ({pw}x{ph})" for name, pw, ph in RESOLUTION_PRESETS]
        custom = ui.t("res_preset_custom")

        def current_label():
            for text, (_n, pw, ph) in zip(preset_labels, RESOLUTION_PRESETS):
                if (cfg["width"], cfg["height"]) == (pw, ph):
                    return text
            return custom

        widest = max(preset_labels + [custom], key=ui.font(10, True).measure)
        preset_btn = ui.make_button(res_row, current_label() + "  ▾", None,
                                    kind="secondary", size=10, padx=16, pady=10,
                                    width_text=widest + "  ▾")

        def choose_preset(pw, ph):
            w_var.set(str(pw))
            h_var.set(str(ph))
            w_commit(False)
            h_commit(False)
            preset_btn.set_text(current_label() + "  ▾")

        def open_presets():
            items = [{"label": text, "checked": text == current_label(),
                      "command": (lambda a=pw, b=ph: choose_preset(a, b))}
                     for text, (_n, pw, ph) in zip(preset_labels, RESOLUTION_PRESETS)]
            app.popup.open(items, anchor=preset_btn, min_width=preset_btn.winfo_width())

        preset_btn.set_command(open_presets)
        preset_btn.pack(side="left")

        # モニター番号
        label(3, "res_monitor")
        mon_row = tk.Frame(grid, bg=T["BG"])
        mon_row.grid(row=3, column=1, sticky="w")
        m_wrap, _m_var, _m_commit = field_entry(mon_row, "monitor", -1, 64, 7, 0)
        m_wrap.pack(side="left")
        hint(mon_row, "res_monitor_hint").pack(side="left", padx=(px(8), 0))

        # ウィンドウ位置
        label(4, "res_position")
        pos_row = tk.Frame(grid, bg=T["BG"])
        pos_row.grid(row=4, column=1, sticky="w")
        x_wrap, _x_var, _x_commit = field_entry(pos_row, "pos_x", -100000, 100000, 7, None)
        x_wrap.pack(side="left")
        tk.Label(pos_row, text=",", bg=T["BG"], fg=T["MUTED"],
                 font=ui.font(10, True)).pack(side="left", padx=px(8))
        y_wrap, _y_var, _y_commit = field_entry(pos_row, "pos_y", -100000, 100000, 7, None)
        y_wrap.pack(side="left")
        hint(pos_row, "res_position_hint").pack(side="left", padx=(px(8), 0))

    # ---- 外観タブ ------------------------------------------------------------
    def _tab_appearance(self, body):
        app, ui = self.app, self.ui
        T, px = ui.T, ui.px
        self._heading(body, ui.t("language_title"), ui.t("language_hint"))
        ui.make_segment(body, [(code, LANG_NAMES[code]) for code in LANG_ORDER],
                        app.set_language, current=app.settings.language,
                        size=10, padx=20, pady=9).pack(anchor="w")

        self._heading(body, ui.t("uisize_title"), ui.t("uisize_hint"))
        ui.make_segment(body, [(key, ui.t("ui_" + key)) for key in UI_SIZE_ORDER],
                        app.set_ui_size, current=app.settings.ui_size,
                        size=10, padx=20, pady=9).pack(anchor="w")

        self._heading(body, ui.t("theme_title"), ui.t("theme_hint"))
        grid = tk.Frame(body, bg=T["BG"])
        grid.pack(anchor="w")
        # 上の段にライトテーマ、下の段にダークテーマを並べる。1 段に 4 つ並ぶよう、
        # 見本の幅をパネルの幅に合わせる（枠の余白 8×2 と線、カードの間の 12 を除いた幅）
        groups = [[t for t in THEME_ORDER if is_light_theme(t) == light] for light in (True, False)]
        cols = max(len(g) for g in groups)
        per_card = (self._content_w - cols * px(12)) // cols
        preview_w = max(px(80), min(px(138), per_card - px(16) - 2 * px(3)))
        for row, group in enumerate(groups):
            for col, theme_id in enumerate(group):
                swatch = self._theme_swatch(grid, theme_id, preview_w)
                swatch.grid(row=row, column=col, padx=(0, px(12)), pady=(0, px(12)),
                            sticky="nw")

    def _theme_swatch(self, parent, theme_id, preview_w=None):
        app, ui = self.app, self.ui
        T, px = ui.T, ui.px
        th = THEMES[theme_id]
        selected = theme_id == ui.theme_id
        card = RoundCard(parent, ui, fill=T["PANEL"],
                         outline=T["ACCENT"] if selected else T["BORDER"],
                         radius=16, pad=8, bw=3 if selected else 1)
        inner = card.inner
        pw = preview_w or px(138)
        ph = pw * 56 // 138  # 見本の縦横比は 138:56 のまま
        cv = tk.Canvas(inner, width=pw, height=ph, bg=T["PANEL"], highlightthickness=0,
                       bd=0, cursor="hand2")
        cv.pack()
        ui.paint_round(cv, pw, ph, px(10), th["BG"], None, 0, T["PANEL"])
        m = px(8)
        cv.create_rectangle(m, m, pw - m, m + px(10), fill=th["PANEL"], outline="")
        cv.create_rectangle(m + px(2), m + px(2), m + px(18), m + px(8), fill=th["ACCENT"], outline="")
        cw = (pw - 2 * m - 2 * px(6)) // 3
        for i in range(3):
            x0 = m + i * (cw + px(6))
            cv.create_rectangle(x0, m + px(15), x0 + cw, ph - m, fill=th["CARD"],
                                outline=th["BORDER"])
            cv.create_rectangle(x0 + px(3), ph - m - px(9), x0 + cw - px(3), ph - m - px(3),
                                fill=th["ACCENT"], outline="")
        # 見本が狭いときは、名前を折り返してカードの幅を見本に合わせる
        tk.Label(inner, text=ui.t("theme_" + theme_id), bg=T["PANEL"], fg=T["TEXT"],
                 font=ui.font(9, True), pady=px(5), cursor="hand2", wraplength=pw,
                 justify="center").pack(fill="x")
        widgets = list(iter_widgets(card))
        for widget in widgets:
            widget.bind("<Button-1>", lambda _e, tid=theme_id: app.set_theme(tid), add="+")
        ui.bind_hover(card, widgets)
        return card
