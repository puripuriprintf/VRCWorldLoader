"""メイン画面：ツールバー・ワールド表示・下部バーを組み立て、各機能をつなぐ。"""

import os
import sys
import threading
import time
import tkinter as tk
import webbrowser
from tkinter import filedialog, messagebox

from . import selfupdate
from .constants import (APP_NAME, APP_USER_MODEL_ID, APP_VERSION, IMAGE_EXTENSIONS, SORT_KEYS,
                        UI_SIZES, UPDATE_CHECK_COOLDOWN, VIEW_LEVELS)
from .i18n import Translator
from .icons import ICON_B64
from .imaging import Image
from .library import WorldLibrary
from .paths import DataPaths
from .settings import AppSettings, clean_dirs
from .thumbnails import ThumbnailLookup, ThumbnailStore
from .ui.dragdrop import classify_paths, enable_file_drop
from .ui.graphics import round_polygon
from .ui.graphics import is_inside
from .ui.kit import UiKit
from .ui.memo_dialog import MemoDialog
from .ui.popup import PopupMenu
from .ui.settings_panel import SettingsPanel
from .ui.tooltip import Tooltip
from .ui.widgets import RoundCard, RoundField
from .ui.world_views import WorldGallery, WorldTable
from .updates import RELEASE_PAGE_PREFIX, Release, check_in_background
from .utils import fav_key, reveal_in_explorer, search_terms, world_matches, world_stem
from .vrchat import VRChatLauncher, apply_resolution_to_registry, is_vrchat_running


class VRChatWorldLoader:
    """アプリ本体。設定・ワールド一覧・サムネイル・画面の各部品をまとめて動かす。"""

    def __init__(self, root, paths=None, check_updates=None, launch_state=None):
        """check_updates=False で更新の確認をしない（テスト用。None なら設定に従う）。
        launch_state：自動更新のあとの起動なら "updated"、失敗したあとなら "failed"。"""
        self.root = root
        self.root.title(APP_NAME)
        self.root.minsize(900, 560)

        self.paths = paths or DataPaths()
        self.paths.migrate_legacy_files()
        self.settings = AppSettings(self.paths.settings_path, self.paths.app_dir)
        self.root.geometry(self.settings.window_size)

        self.translator = Translator(self.settings.language)
        self.ui = UiKit(root, self.translator, self.settings.theme, self.settings.ui_size)
        self.library = WorldLibrary()
        self.thumbnails = ThumbnailStore(self.paths.cache_dir)
        self.thumb_lookup = ThumbnailLookup(self.thumbnails, lambda fn: self.root.after(0, fn))
        self.launcher = VRChatLauncher()

        self.settings_panel = SettingsPanel(self)
        self.popup = PopupMenu(self.ui, root, on_closed=self.settings_panel.regrab)
        self.tooltip = Tooltip(self.ui, root)
        self.gallery = WorldGallery(self)
        self.table = WorldTable(self)

        self.main = None
        self.status = None
        self.render_job = None
        self._tb_wide = None
        self._bt_wide = None
        self.status_text = self.t("status_hint")
        self.selected = None       # 選択中のワールド（クリック・キーボードで選ぶ）
        self.visible_items = []    # いま並んでいるワールド（検索で絞り込んだ後）
        self.search_entry = None
        self.update_info = None    # 新しいバージョンがあれば Release（updates.py）
        self.update_phase = None   # 更新の確認・ダウンロードの状態（update_text を参照）
        self.update_error = ""
        self.update_progress = 0
        self.last_update_check = None  # 最後に「今すぐ確認」で確かめた時刻（time.monotonic）
        self.update_label = None
        self._notice = False       # 移動の引き継ぎなどのお知らせを出している
        self._scroll_to_top = False  # 次の表示で一番上へ戻す（検索の文字を変えたとき）
        # 検索の文字（保存しない）。画面を作り直しても残るよう、ここで1つだけ作る
        self.filter_var = tk.StringVar(master=root)
        self.filter_var.trace_add("write", lambda *_a: self._on_filter_changed())

        self._load_icons()
        self._bind_keys()
        self._build_ui()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        notices = []
        if self.settings.migrated:  # 1.1.0 までの設定から乗り換えた（このあと一度だけ保存する）
            notices.append(self.t("status_migrated",
                                  name=os.path.basename(self.settings.backup_path)))
        self.save_settings()
        self.scan_worlds(notices=notices)
        if self.paths.fallback:
            self._set_status(self.t("status_fallback"))
        if launch_state == "updated":
            self._set_status(self.t("status_updated", version=APP_VERSION))
        elif launch_state == "failed":
            self._set_status(self.t("status_update_failed"))
        self.drop_overlay = None   # ドラッグ中に出す「ここにドロップ」の表示
        self.file_drop = enable_file_drop(self.root, lambda p: self.handle_drop(p),
                                          lambda p: self.show_drop_hint(p))
        self.drop_hwnd = self.file_drop.hwnd if self.file_drop else None
        if check_updates if check_updates is not None else self.settings.check_updates:
            self.root.after(1500, self.check_for_updates)

    def t(self, key, **kwargs):
        return self.translator.t(key, **kwargs)

    # ---- アイコン -------------------------------------------------
    def _load_icons(self):
        self.icon_images = []
        try:
            for size in (256, 64, 32):
                self.icon_images.append(tk.PhotoImage(data=ICON_B64[size]))
            self.root.iconphoto(True, *self.icon_images)
            self.logo_image = self.icon_images[2]
        except tk.TclError:
            self.logo_image = None

    # ---- 設定の保存 / 終了 / ステータス -----------------------------
    def save_settings(self):
        """すべての設定を ドキュメント\\VRCWorldLoader に保存する。"""
        error = self.settings.save()
        if error is not None:
            self._set_status(self.t("status_save_failed", err=error))

    def _on_close(self):
        self.settings_panel.run_commits()
        self._remember_window_size()
        self.save_settings()
        self.root.destroy()

    def _remember_window_size(self):
        try:
            if self.root.state() == "normal":
                self.settings.window_size = f"{self.root.winfo_width()}x{self.root.winfo_height()}"
        except tk.TclError:
            pass

    def _set_status(self, text):
        self.status_text = text
        if self.status is not None:
            try:
                self.status.config(text=text)
            except tk.TclError:
                pass

    # ---- 画面の組み立て -------------------------------------------
    def _build_ui(self):
        """メイン画面を（再）構築。テーマ・言語・UIの大きさの切り替え時にも呼ばれる。"""
        ui = self.ui
        T, px = ui.T, ui.px
        self.root.configure(bg=T["BG"])
        ui.configure_styles()
        self.popup.close()
        if self.main is not None:
            self.main.destroy()
        self.main = tk.Frame(self.root, bg=T["BG"], padx=px(12), pady=px(10))
        self.main.pack(fill="both", expand=True)

        self._build_toolbar(self.main)

        # ---- ワールド表示エリア（アイコン/一覧 と 詳細表示） ----
        self.world_area = tk.Frame(self.main, bg=T["BG"])
        self.world_area.pack(fill="both", expand=True)
        self.gallery.build(self.world_area)
        self.table.build(self.world_area)

        # マウスホイール：通常=スクロール / Ctrl+ホイール=表示サイズ変更
        self.root.bind_all("<MouseWheel>", self._on_mousewheel)
        self.root.bind_all("<Control-MouseWheel>", self.on_ctrl_wheel)

        self._build_bottom_bar(self.main)

    def _build_toolbar(self, main):
        """ツールバー（幅が足りなければ2段に折り返す）。"""
        ui, settings = self.ui, self.settings
        T, px = ui.T, ui.px
        self.toolbar = tk.Frame(main, bg=T["BG"])
        self.toolbar.pack(fill="x", pady=(0, px(8)))

        self.tb_left = tk.Frame(self.toolbar, bg=T["BG"])
        if self.logo_image is not None:
            tk.Label(self.tb_left, image=self.logo_image, bg=T["BG"], bd=0).pack(
                side="left", padx=(0, px(10)))
        tk.Label(self.tb_left, text=APP_NAME, bg=T["BG"], fg=T["TEXT"],
                 font=ui.font(15, True)).pack(side="left")
        self.count_label = tk.Label(self.tb_left, text="", bg=T["BG"], fg=T["MUTED"],
                                    font=ui.font(10, False))
        self.count_label.pack(side="left", padx=(px(12), 0))

        self.tb_controls = tk.Frame(self.toolbar, bg=T["BG"])
        ctl = self.tb_controls
        self._build_search(ctl)

        tk.Label(ctl, text=self.t("sort_by"), bg=T["BG"], fg=T["MUTED"],
                 font=ui.font(9, True)).pack(side="left", padx=(0, px(8)))
        measure = ui.font(10, True).measure
        longest = max((self.t("sort_" + k) for k in SORT_KEYS), key=measure)
        self.sort_button = ui.make_button(
            ctl, self.t("sort_" + settings.sort_key) + "  ▾", self._choose_sort, kind="secondary",
            size=10, padx=16, pady=8, width_text=longest + "  ▾")
        self.sort_button.pack(side="left")
        self.dir_button = ui.make_button(
            ctl, "", self._toggle_sort_direction, kind="secondary", size=10, padx=14, pady=8,
            width_text=max((self.t("asc"), self.t("desc")), key=measure))
        self.dir_button.pack(side="left", padx=(px(8), px(14)))
        self._refresh_dir_button()

        self.view_buttons = ui.make_segment(
            ctl, [(i, self.t("view_" + key)) for i, key in enumerate(VIEW_LEVELS)],
            self._set_view_level, current=settings.view_level, size=10, padx=13, pady=7)
        self.view_buttons.pack(side="left", padx=(0, px(14)))

        # 再読み込みボタン（F5 と同じ）と設定ボタン（歯車）。Pillowが無いときは文字を出す
        self.refresh_button = ui.make_icon_button(ctl, "↻", self.rescan, icon="refresh")
        self.refresh_button.pack(side="left", padx=(0, px(8)))
        self.tooltip.attach(self.refresh_button, lambda: self.t("refresh_tip"))
        self.menu_button = ui.make_icon_button(ctl, "⚙", self.settings_panel.toggle, icon="gear")
        self.menu_button.pack(side="left")

        self._tb_wide = None
        self.toolbar.bind("<Configure>", lambda e: self._layout_toolbar(e.width))
        self.tb_left.pack(side="left")
        self.tb_controls.pack(side="right")

    def _build_search(self, parent):
        """検索欄（ワールド名とメモで絞り込む）。空で入力していないときは説明を薄く出す。"""
        ui = self.ui
        T, px = ui.T, ui.px
        field = RoundField(parent, ui, self.filter_var, width_chars=16, size=10)
        field.pack(side="left", padx=(0, px(14)))
        entry = self.search_entry = field.entry
        font = ui.font(10, False)
        placeholder = tk.Label(entry, text=self.t("search_placeholder"), bg=T["FIELD"],
                               fg=T["MUTED"], font=font, bd=0, padx=0, pady=0, cursor="xterm")
        clear = tk.Label(entry, text="✕", bg=T["FIELD"], fg=T["MUTED"], font=font, bd=0,
                         padx=px(2), cursor="hand2")
        self.search_clear = clear
        self.tooltip.attach(clear, lambda: self.t("search_clear"))

        def refresh(_e=None):
            try:
                focused = entry.focus_get() is entry
            except (tk.TclError, KeyError):
                focused = False
            empty = not self.filter_var.get()
            if empty and not focused:
                placeholder.place(x=0, rely=0.5, anchor="w")
            else:
                placeholder.place_forget()
            if empty:
                clear.place_forget()
            else:
                clear.place(relx=1.0, rely=0.5, anchor="e")
            field.set_border(T["ACCENT"] if focused else T["BORDER"])

        self._refresh_search = refresh
        placeholder.bind("<Button-1>", lambda _e: entry.focus_set())
        clear.bind("<Button-1>", lambda _e: (self.clear_search(), "break")[1])
        clear.bind("<Enter>", lambda _e: clear.configure(fg=T["TEXT"]))
        clear.bind("<Leave>", lambda _e: clear.configure(fg=T["MUTED"]))
        entry.bind("<FocusIn>", refresh, add="+")
        entry.bind("<FocusOut>", refresh, add="+")
        entry.bind("<Escape>", lambda _e: (self.clear_search(), "break")[1])
        entry.bind("<Down>", lambda _e: (self._move_from_search(), "break")[1])
        entry.bind("<Return>", lambda _e: (self._move_from_search(), "break")[1])
        refresh()

    def _build_bottom_bar(self, main):
        """下部バー（角丸パネル：起動モード・プロファイル／ステータス）。"""
        ui, settings = self.ui, self.settings
        T, px = ui.T, ui.px
        bottom = RoundCard(main, ui, fill=T["PANEL"], radius=18, pad=10, outer=T["BG"])
        bottom.pack(fill="x", pady=(px(8), 0))
        inner = bottom.inner

        self.bottom_row = tk.Frame(inner, bg=T["PANEL"])
        self.bottom_row.pack(fill="x")
        self.bt_mode = tk.Frame(self.bottom_row, bg=T["PANEL"])
        tk.Label(self.bt_mode, text=self.t("launch_mode"), bg=T["PANEL"], fg=T["MUTED"],
                 font=ui.font(9, True)).pack(side="left", padx=(px(6), px(8)))
        self.mode_buttons = ui.make_segment(
            self.bt_mode,
            [("vr", self.t("mode_vr"), "vr"), ("desktop", self.t("mode_desktop"), "desktop")],
            self._set_mode, current=settings.mode, size=10, padx=16, pady=8, equal=True)
        self.mode_buttons.pack(side="left")

        self.bt_prof = tk.Frame(self.bottom_row, bg=T["PANEL"])
        tk.Label(self.bt_prof, text=self.t("profile"), bg=T["PANEL"], fg=T["MUTED"],
                 font=ui.font(9, True)).pack(side="left", padx=(0, px(8)))
        self.profile_buttons = ui.make_segment(
            self.bt_prof, [(i, str(i)) for i in range(6)],
            self._set_profile, current=settings.profile, size=10, padx=15, pady=8)
        self.profile_buttons.pack(side="left")

        self._bt_wide = None
        self.bottom_row.bind("<Configure>", lambda e: self._layout_bottom(e.width))
        self.bt_mode.pack(side="left")
        self.bt_prof.pack(side="left", padx=(px(20), 0))

        status_row = tk.Frame(inner, bg=T["PANEL"])
        status_row.pack(fill="x", pady=(px(6), 0))
        tk.Label(status_row, text=self.t("credit"), bg=T["PANEL"], fg=T["MUTED"],
                 font=ui.font(8, False)).pack(side="right", padx=(px(12), px(6)))
        # 新しいバージョンのお知らせ（クリックで設定を開く。更新のボタンは設定の「一般」にある）
        self.update_label = tk.Label(status_row, text="", bg=T["PANEL"], fg=T["ACCENT"],
                                     font=ui.font(9, True), cursor="hand2")
        self.update_label.bind("<Button-1>", lambda _e: self.open_update_settings())
        self.tooltip.attach(self.update_label, lambda: self.t("update_tip"))
        self._show_update_notice()
        self.status = tk.Label(status_row, text=self.status_text, bg=T["PANEL"],
                               fg=T["ACCENT_2"], font=ui.font(9, False), anchor="w",
                               justify="left")
        self.status.pack(side="left", fill="x", expand=True, padx=(px(6), 0))
        # 長い文（VRC Search の注意書きなど）は、幅に収まらなければ折り返す
        self.status.bind("<Configure>", lambda e: e.widget.configure(
            wraplength=max(1, e.width - px(4))))

    def _layout_bottom(self, width):
        need = self.bt_mode.winfo_reqwidth() + self.bt_prof.winfo_reqwidth() + self.ui.px(30)
        wide = width >= need
        if self._bt_wide == wide:
            return
        self._bt_wide = wide
        self.bt_mode.pack_forget()
        self.bt_prof.pack_forget()
        if wide:
            self.bt_mode.pack(side="left")
            self.bt_prof.pack(side="left", padx=(self.ui.px(20), 0))
        else:
            self.bt_mode.pack(side="top", anchor="w")
            self.bt_prof.pack(side="top", anchor="w", pady=(self.ui.px(8), 0))

    def _layout_toolbar(self, width):
        need = self.tb_left.winfo_reqwidth() + self.tb_controls.winfo_reqwidth() + self.ui.px(24)
        wide = width >= need
        if self._tb_wide == wide:
            return
        self._tb_wide = wide
        self.tb_left.pack_forget()
        self.tb_controls.pack_forget()
        if wide:
            self.tb_left.pack(side="left")
            self.tb_controls.pack(side="right")
        else:
            self.tb_left.pack(side="top", anchor="w")
            self.tb_controls.pack(side="top", anchor="e", pady=(self.ui.px(8), 0))

    def _rebuild_ui(self):
        """テーマ／言語の変更を画面全体へ即時反映する。"""
        self._build_ui()
        self._update_count()
        self.render()
        self.settings_panel.rebuild()

    # ---- 更新のお知らせ・自動更新 --------------------------------------
    def check_for_updates(self, manual=False):
        """裏で GitHub の最新リリースを確かめる。新しければ画面の下にお知らせを出す。
        manual（設定の「今すぐ確認」）なら、確かめている間と結果を設定パネルに出す。"""
        on_done = None
        if manual:
            if self.update_phase in ("checking", "downloading"):
                return  # 確かめている途中・ダウンロード中は、もう一度は始めない
            wait = self.update_check_wait()
            if wait > 0:  # 続けて押されたとき（2 度目から）は問い合わせず、待つ時間を知らせる
                self.settings_panel.set_update_text(self.t("update_wait", seconds=wait))
                return
            self.last_update_check = time.monotonic()  # 起動したときの自動の確認は数えない
            self.update_phase = "checking"
            self._refresh_update_ui(rebuild=False)  # 文字だけ変える（ボタンは消さない）

            def on_done(ok):
                self.update_phase = "latest" if ok else "check_failed"
                self._refresh_update_ui(rebuild=False)
        check_in_background(self._on_update_found, lambda fn: self.root.after(0, fn), on_done)

    def update_check_wait(self, now=None):
        """「今すぐ確認」をあと何秒待てば押せるか（0 なら今すぐ確かめられる）。
        数えるのは「今すぐ確認」で確かめたときだけなので、1 度目はいつも確かめる。"""
        if self.last_update_check is None:
            return 0
        now = time.monotonic() if now is None else now
        return max(0, int(-(-(UPDATE_CHECK_COOLDOWN - (now - self.last_update_check)) // 1)))

    def _on_update_found(self, release, url=None):
        if url is not None:  # (バージョン, URL) でも受け取る
            release = Release(release, url, {})
        had_info = self.update_info is not None
        self.update_info = release
        self.update_phase = None
        self._show_update_notice()
        self._refresh_update_ui(rebuild=not had_info)  # 「更新して再起動」のボタンが増えるときだけ作り直す

    def _show_update_notice(self):
        label = self.update_label
        if label is None:
            return
        try:
            if self.update_info is None:
                label.pack_forget()
            else:
                label.configure(text="⬆ " + self.t("update_available", version=self.update_info.version))
                label.pack(side="right", padx=(self.ui.px(12), 0))
        except tk.TclError:
            pass

    def open_update_page(self):
        if self.update_info is not None and self.update_info.url.startswith(RELEASE_PAGE_PREFIX):
            webbrowser.open(self.update_info.url)

    def open_update_settings(self):
        """お知らせのクリック：設定の「一般」（更新のボタンがある）を開く。"""
        panel = self.settings_panel
        if panel.is_open:
            panel._set_tab("general")
        else:
            panel.open()

    def can_self_update(self):
        """見つかった新しい版に、このアプリだけで更新できるか（配布した EXE / ZIP で、書き込める場所）。"""
        return selfupdate.updatable_asset(self.update_info) is not None

    def update_version_text(self):
        """設定パネルの「更新のお知らせ」にいつも出す、今のバージョン。"""
        return self.t("update_current", version=APP_VERSION)

    def update_text(self):
        """設定パネルの「更新のお知らせ」に、今のバージョンの下に出す状態（何も無ければ空）。"""
        phase, info = self.update_phase, self.update_info
        if phase == "downloading":
            return self.t("update_downloading", version=info.version, percent=self.update_progress)
        if phase == "error":
            return self.t("update_failed", reason=self.update_error)
        if info is not None:
            text = self.t("update_available", version=info.version)
            if not self.can_self_update():
                text += "\n" + self.t("update_manual_hint")
            return text
        if phase == "checking":
            return self.t("update_checking")
        if phase == "latest":
            return self.t("update_latest")
        if phase == "check_failed":
            return self.t("update_check_failed")
        return ""

    def _refresh_update_ui(self, rebuild=True):
        """設定パネルの「更新のお知らせ」を今の状態に合わせる（ダウンロードの途中は文字だけ）。"""
        panel = self.settings_panel
        if rebuild:
            panel.refresh_general()
        else:
            panel.set_update_text(self.update_text(), error=self.update_phase == "error")

    def start_self_update(self):
        """新しい版をダウンロードして確かめ、差し替えて起動し直す。できないときはリリースのページを開く。"""
        if self.update_info is None or self.update_phase == "downloading":
            return
        kind = selfupdate.install_kind()
        asset = selfupdate.updatable_asset(self.update_info, kind)
        if asset is None:
            self.open_update_page()
            return
        self.update_phase, self.update_progress = "downloading", 0
        self._refresh_update_ui(rebuild=False)
        post = lambda fn: self.root.after(0, fn)  # noqa: E731  裏のスレッドから画面のスレッドへ

        def progress(done, total):
            percent = int(done * 100 / total) if total else 0
            if percent != self.update_progress:
                def show(p=percent):
                    self.update_progress = p
                    self._refresh_update_ui(rebuild=False)
                post(show)

        def run():
            staging = selfupdate.new_staging()
            try:
                path = selfupdate.download(asset, staging, progress)
            except selfupdate.UpdateError as exc:
                selfupdate.cleanup_later([staging])
                post(lambda e=exc: self._update_failed(e))
                return
            post(lambda: self._finish_self_update(kind, path, staging))

        threading.Thread(target=run, name="self-update", daemon=True).start()

    def _finish_self_update(self, kind, path, staging):
        """ダウンロードを確かめたあと：設定を保存して差し替えを始め、アプリを閉じる。"""
        self.settings_panel.run_commits()
        self._remember_window_size()
        self.save_settings()
        try:
            selfupdate.start_update(kind, path, staging)
        except (selfupdate.UpdateError, OSError) as exc:
            selfupdate.cleanup_later([staging])
            self._update_failed(exc)
            return
        self.root.destroy()

    def _update_failed(self, exc):
        reason = str(exc)
        key = "update_err_verify" if reason in ("sha256", "size", "zip") else "update_err_download"
        self.update_phase, self.update_error = "error", self.t(key)
        self._refresh_update_ui(rebuild=False)

    # ---- 検索フォルダー / ドラッグ＆ドロップ ----------------------------
    def add_search_dir(self, folder):
        """検索フォルダーを追加して読み込み直す。すでに探す対象なら False。"""
        folder = os.path.normpath(folder)
        # 同じフォルダーか、登録済みのフォルダーの中（サブフォルダーも探すので、もう入っている）
        if self._folder_covered(folder):
            self._set_status(self.t("status_folder_exists", name=folder))
            return False
        self.settings.search_dirs = clean_dirs(self.settings.search_dirs + [folder])
        self.scan_worlds(notices=[self.t("status_folder_added", name=folder)])
        self.settings_panel.refresh_general()
        return True

    def remove_search_dir(self, folder):
        """検索フォルダーから外す（最後の 1 つは外さない）。"""
        dirs = [d for d in self.settings.search_dirs if fav_key(d) != fav_key(folder)]
        if not dirs or len(dirs) == len(self.settings.search_dirs):
            return False
        self.settings.search_dirs = dirs
        self.scan_worlds(notices=[self.t("status_folder_removed", name=folder)])
        self.settings_panel.refresh_general()
        return True

    def _folder_covered(self, folder):
        """folder が検索フォルダーか、その中のフォルダーか（もう探す対象になっている）。"""
        key = fav_key(os.path.normpath(folder))
        return any(key == fav_key(d) or key.startswith(fav_key(d).rstrip("\\/") + os.sep)
                   for d in self.settings.search_dirs)

    def drop_plan(self, paths):
        """ドロップしたら何が起きるか：(落とせるか, 見出し, 説明の行のリスト)。"""
        worlds, folders = classify_paths(paths)

        def names(items, key):
            lines = [self.t(key, name=os.path.basename(p.rstrip("\\/")) or p) for p in items[:3]]
            if len(items) > 3:
                lines.append(self.t("drop_more", n=len(items) - 3))
            return lines

        lines = []
        if len(worlds) == 1:
            lines += names(worlds, "drop_launch")
        lines += names([f for f in folders if not self._folder_covered(f)], "drop_add_folder")
        lines += names([f for f in folders if self._folder_covered(f)], "drop_folder_exists")
        if folders or len(worlds) == 1:
            if len(worlds) > 1:
                lines.append(self.t("status_drop_one"))
            return True, self.t("drop_title"), lines
        reason = "status_drop_one" if len(worlds) > 1 else "status_drop_unsupported"
        return False, self.t("drop_refused"), [self.t(reason)]

    def show_drop_hint(self, paths):
        """ドラッグがウィンドウに入ったら（paths）「ここにドロップ」を出し、出たら（None）消す。"""
        if self.drop_overlay is not None:
            try:
                self.drop_overlay.destroy()
            except tk.TclError:
                pass
            self.drop_overlay = None
        if paths is None:
            return
        self.popup.close()
        self.tooltip.hide()
        ok, title, lines = self.drop_plan(paths)
        ui = self.ui
        T, px = ui.T, ui.px
        canvas = tk.Canvas(self.root, bg=T["BG"], highlightthickness=0, bd=0)
        canvas.place(x=0, y=0, relwidth=1, relheight=1)
        tk.Misc.lift(canvas)  # Canvas.lift は図形を上げる処理なので、部品としての lift を呼ぶ
        self.drop_overlay = canvas

        def draw(_e=None):
            canvas.delete("all")
            w, h = canvas.winfo_width(), canvas.winfo_height()
            m = px(16)
            color = T["ACCENT"] if ok else T["MUTED"]
            # 点線の角丸の枠（落とせるときは選択色で塗る）
            round_polygon(canvas, m, m, w - m, h - m, px(28),
                          fill=T["SEL"] if ok else T["PANEL"], outline=color,
                          width=max(2, px(3)), dash=(px(10), px(8)))
            cx, cy = w // 2, h // 2 - px(40)
            # 下向きの矢印（落とせないときは斜線入りの丸）
            if ok:
                canvas.create_line(cx, cy - px(46), cx, cy + px(10), fill=color,
                                   width=px(8), capstyle="round")
                canvas.create_line(cx - px(26), cy - px(14), cx, cy + px(12), cx + px(26),
                                   cy - px(14), fill=color, width=px(8), capstyle="round",
                                   joinstyle="round")
                canvas.create_line(cx - px(40), cy + px(30), cx + px(40), cy + px(30),
                                   fill=color, width=px(8), capstyle="round")
            else:
                r = px(32)
                canvas.create_oval(cx - r, cy - r - px(8), cx + r, cy + r - px(8),
                                   outline=color, width=px(6))
                canvas.create_line(cx - r * 0.7, cy + r * 0.7 - px(8), cx + r * 0.7,
                                   cy - r * 0.7 - px(8), fill=color, width=px(6))
            text_fg = T["SEL_TEXT"] if ok else T["TEXT"]
            y = cy + px(66)
            canvas.create_text(cx, y, text=title, fill=text_fg, font=ui.font(18, True))
            y += px(40)
            for line in lines:
                canvas.create_text(cx, y, text=line, fill=text_fg if ok else T["MUTED"],
                                   font=ui.font(11, False), width=max(px(100), w - 6 * m))
                y += px(28)

        canvas.bind("<Configure>", draw)
        draw()

    def handle_drop(self, paths):
        """ウィンドウにドロップされたもの：フォルダーは検索フォルダーに加え、
        ワールドファイル（1 つ）は起動する。"""
        self.show_drop_hint(None)
        self.popup.close()
        self.tooltip.hide()
        worlds, folders = classify_paths(paths)
        for folder in folders:
            self.add_search_dir(folder)
        if len(worlds) == 1:
            if worlds[0] in self.library.meta and worlds[0] in self.visible_items:
                self.select_world(worlds[0], see=True)
            self.launch_world(worlds[0])
        elif len(worlds) > 1:
            self._set_status(self.t("status_drop_one"))
        elif not folders:
            self._set_status(self.t("status_drop_unsupported"))

    def _update_count(self):
        if self.library.folder_missing:
            text = self.t("folder_missing")
        elif search_terms(self.filter_var.get()):
            text = self.t("count_filtered", shown=len(self.visible_items),
                          n=len(self.library.worlds))
        else:
            text = self.t("count", n=len(self.library.worlds))
        try:
            self.count_label.config(text=text)
        except tk.TclError:
            pass

    # ---- 検索 ------------------------------------------------------
    def _on_filter_changed(self):
        self._scroll_to_top = True
        if getattr(self, "_refresh_search", None) is not None:
            try:
                self._refresh_search()
            except tk.TclError:
                pass
        self.schedule_render(120)

    def filtered(self, items):
        """検索欄の語をすべて、名前かメモに含むワールドだけにする。"""
        terms = search_terms(self.filter_var.get())
        if not terms:
            return items
        return [p for p in items if world_matches(terms, world_stem(p), self.get_memo(p))]

    def focus_search(self):
        if self.search_entry is None:
            return
        try:
            self.search_entry.focus_set()
            self.search_entry.select_range(0, "end")
            self.search_entry.icursor("end")
        except tk.TclError:
            pass

    def clear_search(self):
        if self.filter_var.get():
            self.filter_var.set("")
        try:
            if self.search_entry is not None and self.root.focus_get() is self.search_entry:
                self.root.focus_set()
        except (tk.TclError, KeyError):
            pass

    def _move_from_search(self):
        """検索欄から結果へ移る（↓ / Enter）。選択中が無ければ先頭を選ぶ。"""
        self.root.focus_set()
        if self.render_job is not None:  # 絞り込みの反映を待たずに今の結果で動く
            self.root.after_cancel(self.render_job)
            self.render()
        self._select_relative("current")

    # ---- 選択とキーボード操作 ----------------------------------------
    def select_world(self, path, focus=False, see=False):
        """path を選択中にしてカードを強調する（詳細表示の表は、表が自分で選択を持つ）。
        focus=True なら検索欄などからキーボードの操作を画面へ戻す。"""
        self.selected = path
        self.gallery.set_selected(path)
        if see:
            self.gallery.see(path)
        if focus:
            self.root.focus_set()

    def _bind_keys(self):
        """メイン画面のキー操作。root（ウィンドウ全体）に付けるので画面を作り直しても残る。"""
        r = self.root
        for seq in ("<Control-f>", "<Control-F>"):
            r.bind(seq, lambda e: self._on_key(e, self.focus_search, in_entry=True))
        r.bind("<F5>", lambda e: self._on_key(e, self.rescan, in_entry=True))
        for seq in ("<Return>", "<KP_Enter>"):
            r.bind(seq, lambda e: self._on_key(e, self._launch_selected))
        for seq in ("<App>", "<Shift-F10>"):
            r.bind(seq, lambda e: self._on_key(e, self._menu_for_selected))
        for key, move in (("Left", -1), ("Right", 1), ("Up", "up"), ("Down", "down"),
                          ("Home", "home"), ("End", "end"), ("Prior", "pageup"),
                          ("Next", "pagedown")):
            r.bind(f"<{key}>", lambda e, m=move: self._on_key(
                e, lambda: self._select_relative(m), nav=True))

    def _on_key(self, event, action, in_entry=False, nav=False):
        """設定パネル・メニューを開いている間と、入力欄で文字を打っている間は反応しない
        （in_entry=True のキーは入力欄でも使える）。nav=True（矢印など）は、詳細表示の
        表が自分で扱うので、表を操作している間は表に任せる。"""
        if self.settings_panel.is_open or self.popup.is_open:
            return None
        widget = event.widget
        if not in_entry and isinstance(widget, (tk.Entry, tk.Text, tk.Spinbox)):
            return None
        if nav and widget is self.table.tree:
            return None
        action()
        return "break"

    def _select_relative(self, move):
        items = self.visible_items
        if not items:
            return
        if VIEW_LEVELS[self.settings.view_level] == "details":
            self.table.focus_selection()  # 表へ移る（以降の矢印キーは表が扱う）
            return
        cols = max(1, self.gallery.columns)
        last = len(items) - 1
        index = items.index(self.selected) if self.selected in items else None
        if index is None:
            new = last if move == "end" else 0
        elif move == "current":
            new = index
        elif move in (-1, 1):
            new = index + move
        elif move == "up":
            new = index - cols if index >= cols else index
        elif move == "down":
            # 下の段が無ければ動かない。下の段が短ければその段の最後へ
            new = min(index + cols, last) if index // cols < last // cols else index
        elif move == "home":
            new = 0
        elif move == "end":
            new = last
        else:  # pageup / pagedown：見えている段の数だけ動く
            rows = self.gallery.visible_rows()
            step = cols * max(1, rows - 1)
            new = index - step if move == "pageup" else index + step
            if move == "pageup" and new < 0:
                new = index % cols
            if move == "pagedown" and new > last:
                new = last if index // cols < last // cols else index
        new = max(0, min(last, new))
        self.select_world(items[new], focus=True, see=True)

    def _launch_selected(self):
        if self.selected in self.visible_items:
            self.launch_world(self.selected)

    def _menu_for_selected(self):
        path = self.selected
        if path not in self.visible_items:
            return
        if VIEW_LEVELS[self.settings.view_level] == "details":
            point = self.table.row_center(path, see=True)
        else:
            self.gallery.see(path)
            self.root.update_idletasks()
            point = self.gallery.card_center(path)
        if point is None:
            return

        class _At:
            x_root, y_root = point
        self.show_context_menu(_At, path)

    # ---- 起動モード / プロファイル / 表示 / 並び替え ---------------
    def _set_mode(self, value):
        self.settings.mode = value
        self.mode_buttons.select(value)
        self.save_settings()

    def _set_profile(self, value):
        self.settings.profile = value
        self.profile_buttons.select(value)
        self.save_settings()

    def _set_view_level(self, level):
        level = max(0, min(len(VIEW_LEVELS) - 1, level))
        self.settings.view_level = level
        self.view_buttons.select(level)
        self.save_settings()
        self.schedule_render(30)

    def _refresh_dir_button(self):
        self.dir_button.set_text(self.t("desc") if self.settings.sort_desc else self.t("asc"))

    def _toggle_sort_direction(self):
        self.settings.sort_desc = not self.settings.sort_desc
        self._refresh_dir_button()
        self.save_settings()
        self.schedule_render(0)

    def _choose_sort(self):
        items = [{"label": self.t("sort_" + k), "checked": k == self.settings.sort_key,
                  "command": (lambda key=k: self.apply_sort(key))} for k in SORT_KEYS]
        self.popup.open(items, anchor=self.sort_button,
                        min_width=self.sort_button.winfo_width())

    def apply_sort(self, key, toggle_same=False):
        settings = self.settings
        if key == settings.sort_key:
            if toggle_same:
                settings.sort_desc = not settings.sort_desc
        else:
            settings.sort_key = key
            settings.sort_desc = key != "name"  # 名前=昇順、日付/サイズ等=新しい/大きい順
        self.sort_button.set_text(self.t("sort_" + settings.sort_key) + "  ▾")
        self._refresh_dir_button()
        self.save_settings()
        self.schedule_render(0)

    # ---- お気に入り ------------------------------------------------
    def is_favorite(self, path):
        return self.settings.worlds.is_favorite(path)

    def toggle_favorite(self, path):
        worlds = self.settings.worlds
        worlds.set_favorite(path, not worlds.is_favorite(path))
        self.save_settings()
        self.schedule_render(0)

    # ---- メモ ------------------------------------------------------
    def get_memo(self, path):
        return self.settings.worlds.memo(path)

    def last_launched(self, path):
        return self.settings.worlds.last_launched(path)

    def edit_memo(self, path):
        MemoDialog(self.ui, self.root, world_stem(path), self.get_memo(path),
                   lambda text, p=path: self.set_memo(p, text))

    def set_memo(self, path, text):
        """メモを保存する。空なら削除。"""
        text = (text or "").strip()
        if text == self.get_memo(path):
            return
        self.settings.worlds.set_memo(path, text)
        if text:
            self._set_status(self.t("status_memo_set", name=world_stem(path)))
        else:
            self._set_status(self.t("status_memo_removed", name=world_stem(path)))
        self.save_settings()
        self.schedule_render(0)

    # ---- テーマ / UIの大きさ / 言語（設定パネルから） ----------------
    def set_theme(self, theme_id):
        if theme_id == self.settings.theme:
            return
        self.settings_panel.run_commits()
        self.settings.theme = theme_id
        self.ui.set_theme(theme_id)
        self.gallery.images.clear()
        self.save_settings()
        self.root.after(10, self._rebuild_ui)

    def set_ui_size(self, size_key):
        if size_key == self.settings.ui_size or size_key not in UI_SIZES:
            return
        self.settings_panel.run_commits()
        self.settings.ui_size = size_key
        self.ui.set_ui_size(size_key)
        self.save_settings()
        self.root.after(10, self._rebuild_ui)

    def set_language(self, lang):
        if lang == self.settings.language:
            return
        self.settings_panel.run_commits()
        self.settings.language = lang
        self.translator.lang = lang
        self.status_text = self.t("status_hint")
        self.save_settings()
        self.root.after(10, self._rebuild_ui)

    # ---- スクロール / ズーム --------------------------------------
    def _pointer_in_world_area(self, event):
        try:
            widget = self.root.winfo_containing(event.x_root, event.y_root)
        except KeyError:
            return False
        if widget is None:
            return False
        return is_inside(widget, self.world_area)

    def _on_mousewheel(self, event):
        self.tooltip.hide()
        if self.popup.is_open:
            return
        if self.settings_panel.is_open:
            # 設定パネルを開いている間は、パネルの上でだけスクロールする
            self.settings_panel.on_mousewheel(event)
            return
        if VIEW_LEVELS[self.settings.view_level] == "details":
            return  # Treeview標準のスクロールに任せる
        if self._pointer_in_world_area(event):
            self.gallery.scroll(event)

    def on_ctrl_wheel(self, event):
        if not self._pointer_in_world_area(event):
            return None
        step = -1 if event.delta > 0 else 1  # 上スクロール=拡大 / 下スクロール=縮小
        new_level = max(0, min(len(VIEW_LEVELS) - 1, self.settings.view_level + step))
        if new_level != self.settings.view_level:
            self._set_view_level(new_level)
        return "break"

    # ---- ワールドの検索と表示 ---------------------------------------
    def scan_worlds(self, status=None, notices=None):
        """検索フォルダーを読み込む。status(件数) を渡すと、読み込んだ後のステータスにする。
        notices（お知らせの文のリスト）があれば、ステータスにはそれを優先して出す。

        読み込んだら記録と照らし合わせ、移動・名前の変更をしたワールドに、お気に入り・
        メモ・最終起動日時・設定したサムネイルを付け替える。"""
        notices = list(notices or [])
        self.gallery.images.clear()
        found = self.library.scan(self.settings.search_dirs)
        moves = self.settings.worlds.reconcile(self.library.worlds)
        for old_path, new_path in moves:
            self.thumbnails.follow_move(old_path, new_path)
        if moves:
            notices.append(self.t("status_moved", n=len(moves)))
        if self.library.missing_folders and found:
            notices.append(self.t("status_some_missing",
                                  names=", ".join(self.library.missing_folders)))
        self.save_settings()
        if self.selected not in self.library.meta:
            self.selected = None
        self.render()
        self._notice = bool(notices)
        if notices:
            self._set_status("  ".join(notices))
        if not found:
            return
        if not notices:
            self._set_status(status(len(self.library.worlds)) if status else self.t("status_hint"))
        self.thumb_lookup.start(
            self.library.worlds,
            on_start=lambda n: self._set_api_status("status_api_searching", n=n),
            on_found=lambda: self._on_thumbnail_found(),
            on_finish=lambda found: self._set_api_status("status_api_done", found=found))

    def _set_api_status(self, key, **kwargs):
        """VRC Search を使っている間・使った後のステータス。注意書きを続けて出す。
        読み込んだときのお知らせ（移動の引き継ぎなど）を出している間は、検索中の表示で
        上書きしない（検索が終わったら、終わった表示にする）。"""
        if self._notice and key == "status_api_searching":
            return
        self._notice = False
        self._set_status(self.t(key, **kwargs) + "  " + self.t("status_api_note"))

    def _on_thumbnail_found(self):
        self.gallery.images.clear()
        self.schedule_render(200)

    def rescan(self):
        """検索フォルダーを読み込み直す（再読み込みボタン / F5）。"""
        self.popup.close()
        self.tooltip.hide()
        # 新しくサムネイルの検索が始まれば、ステータスはそちらの表示になる
        self.scan_worlds(status=lambda n: self.t("status_rescanned", n=n))

    def schedule_render(self, delay=0):
        if self.render_job is not None:
            try:
                self.root.after_cancel(self.render_job)
            except ValueError:
                pass
        self.render_job = self.root.after(delay, self.render)

    def _show_view(self, details):
        if details:
            self.gallery.wrap.pack_forget()
            self.table.wrap.pack(fill="both", expand=True)
        else:
            self.table.wrap.pack_forget()
            self.gallery.wrap.pack(fill="both", expand=True)

    def render(self):
        """今の並び順・表示の大きさで、ワールドを並べ直す。"""
        self.render_job = None
        settings = self.settings
        level_key = VIEW_LEVELS[settings.view_level]
        items = self.filtered(self.library.sorted(settings.sort_key, settings.sort_desc,
                                                  self.is_favorite, self.last_launched))
        self.visible_items = items
        keep_scroll = not self._scroll_to_top
        self._scroll_to_top = False
        self._update_count()

        # 詳細表示（Pillow不要）
        if items and level_key == "details":
            self._show_view(details=True)
            self.table.render(items, keep_scroll=keep_scroll)
            return

        self._show_view(details=False)
        empty = self.t("no_match") if self.library.worlds else None
        self.gallery.render(items, level_key, empty_text=empty, keep_scroll=keep_scroll)

    # ---- 右クリックメニュー / サムネイルの設定 ------------------------
    def show_context_menu(self, event, world_path):
        self.tooltip.hide()
        is_fav = self.is_favorite(world_path)
        has_custom = self.thumbnails.has_custom(world_path)
        has_memo = bool(self.get_memo(world_path))
        items = [
            {"label": self.t("ctx_launch"),
             "command": lambda: self.launch_world(world_path)},
            {"label": self.t("ctx_fav_remove" if is_fav else "ctx_fav_add"),
             "command": lambda: self.toggle_favorite(world_path)},
            {"sep": True, "label": ""},
            {"label": self.t("ctx_memo_edit" if has_memo else "ctx_memo_add"),
             "command": lambda: self.edit_memo(world_path)},
            {"sep": True, "label": ""},
            {"label": self.t("ctx_thumb_set"),
             "command": lambda: self.set_custom_thumbnail(world_path)},
            {"label": self.t("ctx_thumb_reset"), "enabled": has_custom,
             "command": lambda: self.reset_custom_thumbnail(world_path)},
            {"label": self.t("ctx_thumb_refetch"),
             "enabled": Image is not None and not self.thumbnails.has_local_or_custom(world_path),
             "command": lambda: self.refetch_thumbnail(world_path)},
            {"sep": True, "label": ""},
            {"label": self.t("ctx_reveal"),
             "command": lambda: self.reveal_world(world_path)},
        ]
        self.popup.open(items, at=(event.x_root, event.y_root), min_width=self.ui.px(240))

    def set_custom_thumbnail(self, world_path):
        if Image is None:
            messagebox.showinfo(APP_NAME, self.t("info_pillow"), parent=self.root)
            return
        patterns = " ".join("*" + ext for ext in IMAGE_EXTENSIONS)
        file_path = filedialog.askopenfilename(
            parent=self.root, title=self.t("dlg_select_image"),
            filetypes=[(self.t("filetype_images"), patterns), (self.t("filetype_all"), "*.*")])
        if not file_path:
            return
        try:
            self.thumbnails.save_custom(world_path, file_path)
        except Exception as exc:
            messagebox.showerror(self.t("err_image_title"),
                                 self.t("err_image_msg", err=exc), parent=self.root)
            return
        self.gallery.images.clear()
        self._set_status(self.t("status_thumb_set", name=world_stem(world_path)))
        self.schedule_render(0)

    def reset_custom_thumbnail(self, world_path):
        self.thumbnails.remove_custom(world_path)
        self.gallery.images.clear()
        self._set_status(self.t("status_thumb_reset", name=world_stem(world_path)))
        self.schedule_render(0)

    def refetch_thumbnail(self, world_path):
        """VRC Search の画像を消して、もう一度探す（違う画像が付いていたときなど）。"""
        self.thumbnails.forget_api(world_path)
        self.gallery.images.clear()
        self.schedule_render(0)
        name = world_stem(world_path)
        self._set_status(self.t("status_thumb_refetch", name=name))
        self.thumb_lookup.start(
            [world_path],
            on_start=lambda n: self._set_api_status("status_api_searching", n=n),
            on_found=lambda: self._on_thumbnail_found(),
            on_finish=lambda found: self._set_api_status("status_api_done", found=found))

    def reveal_world(self, world_path):
        try:
            ok = reveal_in_explorer(world_path)
        except OSError:
            ok = False
        if not ok:
            self._set_status(self.t("status_reveal_missing", name=os.path.basename(world_path)))

    # ---- 起動 -------------------------------------------------------
    def launch_world(self, world_path):
        settings = self.settings
        exe = settings.game_exe.strip().strip('"')
        if not os.path.isfile(exe):
            messagebox.showerror(self.t("err_exe_title"), self.t("err_exe_msg"), parent=self.root)
            return

        profile = settings.profile
        mode_key = settings.mode
        args = self.launcher.build_args(exe, world_path, profile, mode_key, settings.launch_args)

        # 解像度：起動の直前に、現在の起動モード（VR/デスクトップ）用の設定をレジストリへ書き込む
        res_suffix, res_note = self._apply_resolution(mode_key)

        try:
            self.launcher.start(args)
        except OSError as exc:
            messagebox.showerror(self.t("err_launch_title"), str(exc), parent=self.root)
            return

        settings.worlds.mark_launched(world_path)
        self.save_settings()
        mode_text = self.t("mode_desktop_short" if mode_key == "desktop" else "mode_vr_short")
        status = self.t("status_launched", name=os.path.basename(world_path),
                        profile=profile, mode=mode_text + res_suffix)
        if res_note:
            status += "  " + res_note
        self._set_status(status)
        if settings.sort_key == "launched":
            self.schedule_render(0)

    def _apply_resolution(self, mode_key):
        """戻り値: (ステータスに付ける解像度表記, 注意メッセージ)"""
        cfg = self.settings.resolution.get(mode_key)
        if not cfg or not cfg["enabled"]:
            return "", ""
        if is_vrchat_running():
            return "", self.t("res_skipped_running")
        ok, err = apply_resolution_to_registry(cfg)
        if not ok:
            return "", self.t("res_write_failed", err=err)
        if cfg["width"] > 0 and cfg["height"] > 0:
            return f" / {cfg['width']}x{cfg['height']}", ""
        return "", ""


def main():
    # 自動更新の途中（新しい版がフォルダーを入れ替える）なら、画面は出さずに終わる
    launch_state = selfupdate.handle_command_line(sys.argv[1:])
    if launch_state == "applied":
        return
    # タスクバーにPythonではなく本アプリのアイコンを表示する（Windows）
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_USER_MODEL_ID)
        except Exception:
            pass
    root = tk.Tk()
    VRChatWorldLoader(root, launch_state=launch_state)
    root.mainloop()
