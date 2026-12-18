"""ワールドの表示：アイコン（大・中・小）／一覧のギャラリーと、詳細表示の表。"""

import os
import tkinter as tk
from tkinter import ttk

from ..constants import ICON_CONFIG
from ..imaging import Image, ImageDraw, ImageFont, ImageTk
from ..utils import ellipsize, fav_key, fmt_size, fmt_time, world_stem
from .graphics import iter_widgets
from .widgets import EllipsisLabel, RoundButton, RoundCard


class ThumbnailImages:
    """サムネイル画像（表示する大きさに縮小・角丸にしたもの）のキャッシュ。"""

    MAX_ITEMS = 800

    def __init__(self, ui):
        self.ui = ui
        self._cache = {}

    def clear(self):
        self._cache.clear()

    def trim(self):
        if len(self._cache) > self.MAX_ITEMS:
            self._cache.clear()

    def _placeholder(self, width, height):
        T = self.ui.T
        image = Image.new("RGB", (width, height), T["PH"])
        draw = ImageDraw.Draw(image)
        draw.rectangle((0, height - 4, width, height), fill=T["ACCENT"])
        if width >= 140:
            try:
                font = ImageFont.truetype("arial.ttf", max(10, width // 16))
            except OSError:
                font = ImageFont.load_default()
            label = "NO THUMBNAIL"
            bbox = draw.textbbox((0, 0), label, font=font)
            draw.text(((width - (bbox[2] - bbox[0])) / 2, height / 2 - (bbox[3] - bbox[1]) / 2),
                      label, fill=T["MUTED"], font=font)
        return image

    def get(self, thumb_path, width, height, radius=0):
        key = (thumb_path or "", width, height, self.ui.theme_id, radius)
        photo = self._cache.get(key)
        if photo is not None:
            return photo
        try:
            if thumb_path:
                with Image.open(thumb_path) as source:
                    image = source.convert("RGB")
                    image.thumbnail((width, height), Image.Resampling.LANCZOS)
                    background = Image.new("RGB", (width, height), self.ui.T["CARD_DARK"])
                    background.paste(image, ((width - image.width) // 2,
                                             (height - image.height) // 2))
                    image = background
            else:
                image = self._placeholder(width, height)
        except Exception:
            image = self._placeholder(width, height)
        if radius > 0:
            S = 4
            mask = Image.new("L", (width * S, height * S), 0)
            ImageDraw.Draw(mask).rounded_rectangle(
                (0, 0, width * S - 1, height * S - 1), radius=radius * S, fill=255)
            image = image.convert("RGBA")
            image.putalpha(mask.resize((width, height), Image.Resampling.LANCZOS))
        photo = ImageTk.PhotoImage(image)
        self._cache[key] = photo
        return photo


class WorldGallery:
    """アイコン（大・中・小）と一覧の表示。スクロールできるキャンバスにカードを並べる。

    画面の作り直し（テーマ・言語の変更）では build() で部品だけを作り直し、
    画像のキャッシュや前回の幅などの状態は引き継ぐ。
    """

    def __init__(self, app):
        self.app = app
        self.ui = app.ui
        self.images = ThumbnailImages(app.ui)
        self.wrap = None
        self.canvas = None
        self.frame = None
        self._frame_item = None
        self._scroll_token = 0
        self._last_canvas_w = 0
        self._cards = {}    # ワールドファイルのパス -> カード（いま並んでいるもの）
        self.columns = 1    # いまの列数（キーボードの上下移動に使う）

    # ---- 部品 ----------------------------------------------------------------
    def build(self, parent):
        ui = self.ui
        T, px = ui.T, ui.px
        self.wrap = tk.Frame(parent, bg=T["BG"])
        self.canvas = tk.Canvas(self.wrap, highlightthickness=0,
                                background=T["BG"], yscrollincrement=px(40))
        scrollbar = ttk.Scrollbar(self.wrap, orient="vertical",
                                  command=self.canvas.yview,
                                  style="Dark.Vertical.TScrollbar")
        self.canvas.configure(yscrollcommand=scrollbar.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y", padx=(px(4), 0))
        self.frame = None
        self._reset_frame()
        self.canvas.bind("<Configure>", self._on_canvas_configure)

    def _reset_frame(self):
        """ギャラリー枠を作り直す（前回表示の列設定が残って間隔が不均等になるのを防ぐ）。"""
        if self.frame is not None:
            try:
                self.canvas.delete(self._frame_item)
            except tk.TclError:
                pass
            self.frame.destroy()
        self.frame = tk.Frame(self.canvas, background=self.ui.T["BG"])
        self._frame_item = self.canvas.create_window(
            (0, 0), window=self.frame, anchor="nw",
            width=max(self.canvas.winfo_width(), 1))
        self.frame.bind("<Configure>", lambda _e: self._update_scrollregion())

    # ---- スクロール ------------------------------------------------------------
    def _update_scrollregion(self):
        """スクロール範囲を (0, 0) からギャラリーの下端までにする。
        中身が窓より低いときは窓の高さにそろえ、余白へスクロールできないようにする。"""
        try:
            bbox = self.canvas.bbox(self._frame_item)
            view_h = self.canvas.winfo_height()
        except tk.TclError:
            return
        content_h = bbox[3] if bbox else 0
        width = max(self.canvas.winfo_width(), 1)
        self.canvas.configure(scrollregion=(0, 0, width, max(content_h, view_h)))
        if content_h <= view_h:
            self.canvas.yview_moveto(0)

    def fits(self):
        """ギャラリーが窓の高さに収まっている（スクロール不要）か。"""
        try:
            bbox = self.canvas.bbox(self._frame_item)
            return (bbox[3] if bbox else 0) <= self.canvas.winfo_height()
        except tk.TclError:
            return True

    def scroll(self, event):
        """ホイールでスクロールする（中身が収まっているときは動かさない）。"""
        if not self.fits():
            self.canvas.yview_scroll(int(-1 * (event.delta / 120)) * 2, "units")

    def _on_canvas_configure(self, event):
        self.canvas.itemconfigure(self._frame_item, width=event.width)
        self._update_scrollregion()
        if event.width != self._last_canvas_w:
            self._last_canvas_w = event.width
            self.app.schedule_render(80)

    # ---- 選択 ----------------------------------------------------------------
    def set_selected(self, path):
        """path のカードを選択中の見た目にする（None なら選択なし）。"""
        for card_path, card in self._cards.items():
            try:
                card.set_selected(card_path == path)
            except tk.TclError:
                pass

    def see(self, path):
        """path のカードが見えるようにスクロールする。"""
        card = self._cards.get(path)
        if card is None:
            return
        try:
            self.canvas.update_idletasks()
            bbox = self.canvas.bbox(self._frame_item)
            view_h = self.canvas.winfo_height()
            total = max(bbox[3] if bbox else 0, view_h)
            top = card.winfo_y()
            bottom = top + card.winfo_height()
            current = self.canvas.canvasy(0)
        except tk.TclError:
            return
        if total <= view_h:
            return
        # スクロールは yscrollincrement の倍数に丸められるので、切れないよう外側へ丸める
        inc = max(1, int(self.canvas.cget("yscrollincrement") or 1))
        margin = self.ui.px(4)
        if top - margin < current:
            target = max(0, top - margin) // inc * inc
        elif bottom + margin > current + view_h:
            target = -(-(bottom + margin - view_h) // inc) * inc
        else:
            return
        # 下端を超えた分は Tk が丸めた後に範囲内へ戻すので、ここでは切り詰めない
        # （先に切り詰めると、刻みへの丸めで下端まで届かないことがある）
        self.canvas.yview_moveto(target / total)

    def visible_rows(self):
        """窓に見えている段の数（だいたい。PageUp / PageDown の移動量に使う）。"""
        cards = list(self._cards.values())
        try:
            row_h = cards[0].winfo_height() if cards else 0
            return max(1, self.canvas.winfo_height() // max(1, row_h))
        except tk.TclError:
            return 1

    def card_center(self, path):
        """カードの中央（画面座標）。無ければ None。"""
        card = self._cards.get(path)
        if card is None:
            return None
        try:
            return (card.winfo_rootx() + card.winfo_width() // 2,
                    card.winfo_rooty() + card.winfo_height() // 2)
        except tk.TclError:
            return None

    # ---- 表示 ----------------------------------------------------------------
    def render(self, items, level_key, empty_text=None, keep_scroll=True):
        """items を level_key（large / medium / small / list）の形で並べる。
        keep_scroll=False なら一番上から表示する（検索の文字を変えたときなど）。"""
        T = self.ui.T
        self.canvas.update_idletasks()
        y0 = self.canvas.yview()[0] if keep_scroll else 0.0
        if not keep_scroll:
            self.canvas.yview_moveto(0)
        self._reset_frame()
        self._cards = {}
        self.columns = 1
        self.images.trim()

        if not items:
            tk.Label(self.frame, text=empty_text or self.ui.t("no_worlds"), bg=T["BG"], fg=T["MUTED"],
                     font=self.ui.font(12, False)).grid(row=0, column=0, padx=20, pady=40)
            return
        if Image is None:
            tk.Label(self.frame, text=self.ui.t("need_pillow"), bg=T["BG"], fg=T["MUTED"],
                     font=self.ui.font(12, False)).grid(row=0, column=0, padx=20, pady=40)
            return

        avail = max(self.canvas.winfo_width(), 400)
        if level_key == "list":
            self._render_list(items, avail)
        else:
            self._render_icons(items, level_key, avail)
        self.set_selected(self.app.selected)

        # 角丸カードは描画後にサイズが確定するため、少し待ってスクロール位置を復元する
        self._scroll_token += 1
        token = self._scroll_token

        def restore():
            if token != self._scroll_token:
                return
            try:
                self._update_scrollregion()
                if not self.fits():
                    self.canvas.yview_moveto(y0)
            except tk.TclError:
                pass

        self.app.root.after(120, restore)

    def _fav_button(self, parent, path, size, padx=8, pady=4, bg=None, follow=False):
        T = self.ui.T
        fav = self.app.is_favorite(path)
        return RoundButton(parent, self.ui, "★" if fav else "☆",
                           lambda p=path: self.app.toggle_favorite(p),
                           bg or T["BTN"], T["BTN_HOVER"], T["GOLD"] if fav else T["MUTED"],
                           size=size, padx=padx, pady=pady, circle=True, follow_outer=follow)

    def _memo_label(self, parent, path, font, anchor):
        """メモを1行で表示するラベル（全文はカードにマウスを乗せると吹き出しで出る）。"""
        T = self.ui.T
        return EllipsisLabel(parent, self.app.get_memo(path), font, bg=T["CARD"], fg=T["MUTED"],
                             anchor=anchor, cursor="hand2", bd=0, pady=0)

    def _bind_card(self, card, path, launch_widgets):
        """クリックで選択・ダブルクリックで起動・ホバーで色替え（メモがあれば吹き出しで全文）・
        右クリックでメニュー。"""
        app = self.app
        self._cards[path] = card
        for widget in launch_widgets:
            widget.bind("<Double-Button-1>", lambda _e, p=path: app.launch_world(p))
        widgets = list(iter_widgets(card))
        self.ui.bind_hover(card, widgets)
        for w in widgets:
            w.bind("<ButtonPress-1>", lambda _e, p=path: app.select_world(p, focus=True), add="+")
            w.bind("<Button-3>", lambda e, p=path: (app.select_world(p, focus=True),
                                                    app.show_context_menu(e, p)))
        if app.get_memo(path).strip():
            app.tooltip.attach_area(card, lambda p=path: app.get_memo(p).strip())

    def _render_icons(self, items, level_key, avail):
        ui, app = self.ui, self.app
        T = ui.T
        cfg = ICON_CONFIG[level_key]
        nom_tw, nom_th = cfg["tw"], cfg["th"]
        gap, pad = ui.px(4), ui.px(8)
        overhead = 2 * pad + 2 * gap + 4
        # 標準の幅にいちばん近くなる列数を選び、カード（サムネイルも）を窓幅いっぱいに広げる／縮める
        best = None
        for c in range(1, avail // max(1, int(nom_tw * 0.7)) + 2):
            tw_c = avail // c - overhead
            if nom_tw * 0.8 <= tw_c <= nom_tw * 1.3:
                score = abs(tw_c - nom_tw)
                if best is None or score < best[0]:
                    best = (score, c, tw_c)
        if best:
            _score, columns, tw = best
        else:
            columns, tw = max(1, avail // (nom_tw + overhead)), nom_tw
        th = max(1, int(round(tw * nom_th / nom_tw)))
        name_font = ui.font(cfg["font"], True)
        max_chars = max(8, int(tw / (cfg["font"] * ui.scale * 1.25))) * cfg["lines"]
        # メモの行は、どれかのワールドにメモがあるときだけ作る（全カードの高さをそろえるため全員に）
        show_memo = any(app.get_memo(path) for path in items)
        memo_font = ui.font(max(7, cfg["font"] - 1), False)
        block_h = (name_font.metrics("linespace") * cfg["lines"]
                   + memo_font.metrics("linespace") + ui.px(2) + ui.px(2))

        for index, path in enumerate(items):
            row, col = divmod(index, columns)
            card = RoundCard(self.frame, ui, fill=T["CARD"], outline=T["BORDER"],
                             radius=16, pad=8)
            card.grid(row=row, column=col, padx=gap, pady=gap, sticky="n")
            inner = card.inner

            photo = self.images.get(app.thumbnails.resolve(path), tw, th, radius=ui.px(10))
            image_label = tk.Label(inner, image=photo, bg=T["CARD"], cursor="hand2", bd=0)
            image_label.pack()

            name_text = ellipsize(world_stem(path), max_chars)
            if not show_memo:
                name_label = tk.Label(inner, text=name_text, bg=T["CARD"], fg=T["TEXT"],
                                      wraplength=tw, justify="center", height=cfg["lines"],
                                      font=name_font, cursor="hand2")
                name_label.pack(fill="x", pady=(ui.px(6), ui.px(5)))
                launch_widgets = [card, inner, image_label, name_label]
            else:
                # 名前（最大 lines 行）とメモ（1行）を、高さを固定した枠に上から詰めて並べる。
                # メモは名前のすぐ下に付き、名前が1行でも2行でもカードの高さは変わらない
                block = tk.Frame(inner, bg=T["CARD"], height=block_h, cursor="hand2")
                block.pack(fill="x", pady=(ui.px(6), ui.px(5)))
                block.pack_propagate(False)
                name_label = tk.Label(block, text=name_text, bg=T["CARD"], fg=T["TEXT"],
                                      wraplength=tw, justify="center", font=name_font,
                                      cursor="hand2", bd=0, pady=0)
                name_label.pack(fill="x")
                memo_label = self._memo_label(block, path, memo_font, anchor="center")
                memo_label.pack(fill="x", pady=(ui.px(2), 0))
                launch_widgets = [card, inner, image_label, block, name_label, memo_label]

            btn_row = tk.Frame(inner, bg=T["CARD"])
            btn_row.pack(fill="x")
            launch_btn = ui.make_button(
                btn_row, ui.t("launch_btn"), lambda p=path: app.launch_world(p),
                kind="primary", size=cfg["btn"], padx=10, pady=cfg["bpad"])
            launch_btn.pack(side="left", fill="x", expand=True)
            fav_btn = self._fav_button(btn_row, path, cfg["btn"] + 2, padx=8, pady=cfg["bpad"])
            fav_btn.pack(side="left", padx=(ui.px(6), 0))

            self._bind_card(card, path, launch_widgets)

        self.columns = columns
        # 端数のぶんは、列の間に均等に配る（右だけに余白が残らない）
        for col in range(columns):
            self.frame.grid_columnconfigure(col, weight=1)

    def _render_list(self, items, avail):
        ui, app = self.ui, self.app
        T = ui.T
        tw, th = 48, 27
        columns = max(1, avail // ui.px(330))
        self.columns = columns
        show_memo = any(app.get_memo(path) for path in items)
        memo_font = ui.font(8, False)
        for index, path in enumerate(items):
            row, col = divmod(index, columns)
            card = RoundCard(self.frame, ui, fill=T["CARD"], outline=T["BORDER"],
                             radius=14, pad=6)
            card.grid(row=row, column=col, padx=ui.px(3), pady=ui.px(2), sticky="we")
            inner = card.inner

            photo = self.images.get(app.thumbnails.resolve(path), tw, th, radius=ui.px(6))
            image_label = tk.Label(inner, image=photo, bg=T["CARD"], bd=0, cursor="hand2")
            image_label.pack(side="left")

            fav_btn = self._fav_button(inner, path, 10, padx=7, pady=3, bg=T["CARD"], follow=True)
            fav_btn.pack(side="right")

            name_label = tk.Label(inner, text=ellipsize(world_stem(path), 26), bg=T["CARD"],
                                  fg=T["TEXT"], font=ui.font(9, False), anchor="w",
                                  cursor="hand2")
            launch_widgets = [card, inner, image_label, name_label]
            if show_memo:  # 名前の右に、残りの幅でメモを1行
                name_label.pack(side="left", padx=(ui.px(8), ui.px(4)))
                memo_label = self._memo_label(inner, path, memo_font, anchor="w")
                memo_label.pack(side="left", fill="x", expand=True, padx=(ui.px(4), ui.px(4)))
                launch_widgets.append(memo_label)
            else:
                name_label.pack(side="left", fill="x", expand=True, padx=(ui.px(8), ui.px(4)))

            self._bind_card(card, path, launch_widgets)

        for col in range(columns):
            self.frame.grid_columnconfigure(col, weight=1, uniform="listcol")


class WorldTable:
    """詳細表示（表）。見出しのクリックで並び替え、★列のクリックでお気に入りの切り替え。"""

    def __init__(self, app):
        self.app = app
        self.ui = app.ui
        self.wrap = None
        self.tree = None
        self.columns = []
        self._paths = {}  # 行ID -> ワールドファイルのパス
        self._iids = {}   # ワールドファイルのパス -> 行ID

    def build(self, parent):
        ui, app = self.ui, self.app
        T, px = ui.T, ui.px
        self.wrap = tk.Frame(parent, bg=T["BG"])
        self.columns = [
            # (列ID, 見出しキー, ソートキー, 幅, 配置)
            ("fav", "col_fav", None, px(46), "center"),
            ("name", "col_name", "name", px(240), "w"),
            ("memo", "col_memo", None, px(200), "w"),
            ("folder", "col_folder", None, px(240), "w"),
            ("added", "col_added", "added", px(140), "w"),
            ("modified", "col_modified", "modified", px(140), "w"),
            ("size", "col_size", "size", px(90), "e"),
            ("launched", "col_launched", "launched", px(140), "w"),
        ]
        self.tree = ttk.Treeview(
            self.wrap, columns=[c[0] for c in self.columns],
            show="headings", selectmode="browse")
        for col, _label, _key, width, anchor in self.columns:
            self.tree.column(col, width=width, anchor=anchor,
                             stretch=(col in ("name", "memo", "folder")), minwidth=px(40))
        tree_scroll = ttk.Scrollbar(self.wrap, orient="vertical",
                                    command=self.tree.yview,
                                    style="Dark.Vertical.TScrollbar")
        self.tree.configure(yscrollcommand=tree_scroll.set)
        self.tree.pack(side="left", fill="both", expand=True)
        tree_scroll.pack(side="right", fill="y", padx=(px(4), 0))
        self.tree.tag_configure("even", background=T["CARD"])
        self.tree.tag_configure("odd", background=T["CARD_ALT"])
        self.tree.tag_configure("fav", foreground=T["GOLD"])
        self.tree.bind("<Configure>", self._fit_columns)
        self.tree.bind("<Button-1>", self._on_click)
        self.tree.bind("<Double-Button-1>", self._on_double)
        self.tree.bind("<Return>", self._on_return)
        self.tree.bind("<<TreeviewSelect>>", self._on_select)
        self.tree.bind("<Button-3>", self._on_right_click)
        self.tree.bind("<Control-MouseWheel>", app.on_ctrl_wheel)
        app.tooltip.attach_cells(self.tree, self._memo_at, self._row_box)
        self.update_headings()

    def _fit_columns(self, event):
        """名前・メモ・フォルダーの列を、画面の幅に合わせて自動で調整する。"""
        fixed = sum(self.tree.column(c, "width") for c in
                    ("fav", "added", "modified", "size", "launched"))
        rest = max(self.ui.px(300), event.width - fixed - self.ui.px(8))
        self.tree.column("name", width=int(rest * 0.32))
        self.tree.column("memo", width=int(rest * 0.30))
        self.tree.column("folder", width=int(rest * 0.38))

    def _memo_at(self, event):
        """マウスの下の行にメモがあるなら、どの列でも長さにかかわらず (行, 全文) を返す。"""
        if self.tree.identify_region(event.x, event.y) != "cell":
            return None, ""
        iid = self.tree.identify_row(event.y)
        memo = self.app.get_memo(self._paths[iid]).strip() if iid in self._paths else ""
        if not memo:
            return None, ""
        return iid, memo

    def _row_box(self, iid):
        """行の (左, 上, 下)（画面座標）。行が見えていなければ None（マウスの右下に出す）。"""
        bbox = self.tree.bbox(iid)
        if not bbox:
            return None
        x, y, _w, h = bbox
        rx, ry = self.tree.winfo_rootx(), self.tree.winfo_rooty()
        return rx + x, ry + y, ry + y + h

    def update_headings(self):
        settings = self.app.settings
        for col, label_key, key, _w, _a in self.columns:
            text = self.ui.t(label_key)
            if key == settings.sort_key:
                text += " ▼" if settings.sort_desc else " ▲"
            if key:
                self.tree.heading(col, text=text,
                                  command=lambda k=key: self.app.apply_sort(k, toggle_same=True))
            else:
                self.tree.heading(col, text=text)

    def render(self, items, keep_scroll=True):
        app = self.app
        y0 = self.tree.yview()[0] if keep_scroll else 0.0
        self.tree.delete(*self.tree.get_children())
        self._paths.clear()
        self._iids.clear()
        self.update_headings()

        for i, path in enumerate(items):
            ctime, mtime, size = app.library.get_meta(path)
            is_fav = app.is_favorite(path)
            values = (
                "★" if is_fav else "☆",
                world_stem(path),
                " ".join(app.get_memo(path).split()),
                os.path.dirname(path),
                fmt_time(ctime),
                fmt_time(mtime),
                fmt_size(size),
                fmt_time(app.settings.last_launched.get(fav_key(path), 0)),
            )
            tags = ["odd" if i % 2 else "even"]
            if is_fav:
                tags.append("fav")
            iid = str(i)
            self.tree.insert("", "end", iid=iid, values=values, tags=tags)
            self._paths[iid] = path
            self._iids[path] = iid
        selected = self._iids.get(app.selected)
        if selected is not None:
            self.tree.selection_set(selected)
            self.tree.focus(selected)
        app.root.update_idletasks()
        self.tree.yview_moveto(y0)

    def focus_selection(self):
        """表にキーボードの操作を移す（選択中の行、無ければ先頭の行を選ぶ）。"""
        iid = self._iids.get(self.app.selected)
        if iid is None:
            children = self.tree.get_children()
            if not children:
                return
            iid = children[0]
        self.tree.focus_set()
        self.tree.selection_set(iid)
        self.tree.focus(iid)
        self.tree.see(iid)

    def row_center(self, path, see=False):
        """行の中央付近（画面座標）。行が見えていなければ None。see=True なら見えるようにする。"""
        iid = self._iids.get(path)
        if iid is None:
            return None
        if see:
            self.tree.see(iid)
            self.tree.update_idletasks()
        bbox = self.tree.bbox(iid)
        if not bbox:
            return None
        x, y, w, h = bbox
        return (self.tree.winfo_rootx() + x + min(w, self.ui.px(160)) // 2,
                self.tree.winfo_rooty() + y + h // 2)

    # ---- イベント ------------------------------------------------------------
    def _on_click(self, event):
        if self.tree.identify_region(event.x, event.y) != "cell":
            return None
        if self.tree.identify_column(event.x) == "#1":
            iid = self.tree.identify_row(event.y)
            if iid in self._paths:
                self.app.toggle_favorite(self._paths[iid])
                return "break"
        return None

    def _on_double(self, event):
        if self.tree.identify_region(event.x, event.y) != "cell":
            return
        if self.tree.identify_column(event.x) == "#1":
            return
        iid = self.tree.identify_row(event.y)
        if iid in self._paths:
            self.app.launch_world(self._paths[iid])

    def _on_select(self, _event):
        selection = self.tree.selection()
        if selection and selection[0] in self._paths:
            self.app.selected = self._paths[selection[0]]

    def _on_return(self, _event):
        selection = self.tree.selection()
        if selection and selection[0] in self._paths:
            self.app.launch_world(self._paths[selection[0]])
        return "break"  # 画面全体の Enter（起動）と二重にしない

    def _on_right_click(self, event):
        iid = self.tree.identify_row(event.y)
        if iid in self._paths:
            self.tree.selection_set(iid)
            self.app.show_context_menu(event, self._paths[iid])
