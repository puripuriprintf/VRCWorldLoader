"""画面を開くテスト（総合テスト）の共通部分。

一時フォルダーにワールドと設定を用意して実際のアプリを起動し、操作して結果を確かめる。
1 つのファイルが 1 つの機能を受け持ち、単独で動く（python tests/system/<名前>.py）。

- 自分の設定・キャッシュ（ドキュメント\\VRCWorldLoader）には触れない（一時フォルダーを使う）
- VRChat は起動しない（起動処理を差し替えて引数だけ記録する）。レジストリにも書かない
- ネットワークには出ない（VRC Search の探索と更新の確認を止める）
- ファイル選択・メッセージの画面は出さない（差し替える）
- 画面の色を撮って確かめる項目があるので、実行中はウィンドウの上に何も重ねず、マウスも動かさない
- 出すモニターは VRCWL_TEST_MONITOR で選べる（tests/monitor.py）
"""
import json
import os
import sys
import tempfile
import time
import tkinter as tk
import traceback

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if REPO not in sys.path:
    sys.path.insert(0, REPO)

from PIL import Image, ImageGrab  # noqa: E402

import vrcwl.app as appmod  # noqa: E402
import vrcwl.ui.settings_panel as panelmod  # noqa: E402
from vrcwl.paths import DataPaths  # noqa: E402
from vrcwl.thumbnails import ThumbnailLookup  # noqa: E402
from vrcwl.ui.graphics import iter_widgets  # noqa: E402
from vrcwl.utils import fav_key  # noqa: E402
from tests.monitor import move, place  # noqa: E402
from tests.tk_wait import pump as tk_pump, speed_up_app  # noqa: E402

# 既定のワールド（中身の大きさは 100, 200, … バイト。Echo だけサブフォルダー）
DEFAULT_WORLDS = ["Alpha", "Bravo", "Charlie", "Delta", os.path.join("sub", "Echo")]


class Stubs:
    """アプリの外へ出る処理の差し替え。呼ばれた内容を記録する（プロセスで 1 回だけ入れる）。"""

    def __init__(self):
        self.dialogs = []          # ("error" / "info", タイトル, 本文)
        self.file_answer = [""]    # ファイル・フォルダー選択の答え
        self.launched = []         # VRChat の起動引数
        self.reg_writes = []       # 解像度の書き込み
        self.reg_result = (True, "")
        self.vrc_running = [False]
        self.lookups = []          # VRC Search で探そうとしたワールド
        self.captured = []         # 開いたメニューの項目
        self.revealed = []         # エクスプローラーで表示したファイル
        self.opened_urls = []      # ブラウザーで開いた URL
        m = appmod
        m.messagebox.showerror = lambda *a, **k: self.dialogs.append(("error",) + a)
        m.messagebox.showinfo = lambda *a, **k: self.dialogs.append(("info",) + a)
        m.filedialog.askopenfilename = lambda **k: self.file_answer[0]
        panelmod.filedialog.askdirectory = lambda **k: self.file_answer[0]
        panelmod.filedialog.askopenfilename = lambda **k: self.file_answer[0]
        m.VRChatLauncher.start = staticmethod(lambda a: self.launched.append(a))
        m.apply_resolution_to_registry = lambda cfg: (self.reg_writes.append(dict(cfg)), self.reg_result)[1]
        m.is_vrchat_running = lambda: self.vrc_running[0]
        m.reveal_in_explorer = lambda p: (self.revealed.append(p), os.path.isfile(p))[1]
        m.webbrowser.open = lambda url: self.opened_urls.append(url)
        ThumbnailLookup.start = lambda _self, worlds, **k: self.lookups.append(list(worlds))
        real_open = m.PopupMenu.open
        stubs = self

        def spy_open(popup, items, **k):
            stubs.captured.append(items)
            return real_open(popup, items, **k)

        m.PopupMenu.open = spy_open


class Report:
    """確かめた結果を記録して、最後にまとめて表示する。"""

    def __init__(self):
        self.results = []
        self.section_name = ""

    def section(self, name):
        self.section_name = name
        print(f"\n=== {name} ===")

    def check(self, name, ok, detail=""):
        self.results.append((self.section_name, name, bool(ok)))
        print(("PASS " if ok else "FAIL ") + name + ("" if ok or detail == "" else f"  [{detail}]"))
        return bool(ok)

    def safely(self, name, fn):
        """例外で止めずに、失敗として記録する。"""
        try:
            fn()
        except Exception:
            self.check(name + "（例外）", False, traceback.format_exc(limit=3))

    def failed(self):
        return [(s, n) for s, n, ok in self.results if not ok]


class Env:
    """一時フォルダーにワールドと設定を用意し、アプリを起動する。

    worlds：ワールドの名前（.vrcw は付けない）。settings：設定ファイルに足す値（形式 2）。
    legacy_settings（env を受け取って辞書を返す関数）を渡すと、その辞書をそのまま設定ファイルに書く
    （形式 1 の設定を書けば、乗り換えの処理を通る）。
    """

    def __init__(self, name, worlds=DEFAULT_WORLDS, settings=None, legacy_settings=None,
                 size=(1200, 800), sizes=None):
        global _stubs
        self.name = name
        self.work = tempfile.mkdtemp(prefix=f"vrcwl_{name}_")
        self.report = Report()
        self.section, self.check, self.safely = self.report.section, self.report.check, self.report.safely
        if _stubs is None:
            _stubs = Stubs()
        self.stubs = _stubs
        self.started = time.time()

        self.data_dir = os.path.join(self.work, "appdata")
        self.worlds_dir = os.path.join(self.work, "worlds")
        os.makedirs(self.data_dir)
        os.makedirs(self.worlds_dir)
        self.WP = []
        for i, n in enumerate(worlds):
            p = os.path.join(self.worlds_dir, n + ".vrcw")
            os.makedirs(os.path.dirname(p), exist_ok=True)
            size_bytes = (sizes[i] if sizes else 100 * (i + 1))
            with open(p, "wb") as f:
                f.write(b"x" * size_bytes)
            self.WP.append(p)
        self.fake_exe = os.path.join(self.work, "VRChat.exe")
        open(self.fake_exe, "wb").close()
        self.dp = DataPaths(self.data_dir)
        if legacy_settings is not None:
            data = dict(legacy_settings(self))
        else:
            data = {"format": 2, "search_dirs": [self.worlds_dir], "language": "ja", "view_level": 0,
                    "game_exe": self.fake_exe}
            data.update(settings or {})
        with open(self.dp.settings_path, "w", encoding="utf-8") as f:
            json.dump(data, f)
        self.tk_errors = []
        self.size = size
        self.start()

    # ---- 起動・終了 ----------------------------------------------------------------
    def start(self, keep_size=False):
        """アプリを起動する。keep_size なら保存した大きさのまま、位置だけそろえる。"""
        self.root = tk.Tk()
        self.root.report_callback_exception = lambda et, ev, tb: self.tk_errors.append(
            "".join(traceback.format_exception(et, ev, tb, limit=4)))
        speed_up_app()  # 吹き出しの待ち時間などを短くする（tests/tk_wait.py）
        self.app = appmod.VRChatWorldLoader(self.root, DataPaths(self.data_dir), check_updates=False)
        if keep_size:
            move(self.root)
        else:
            place(self.root, *self.size)
        self.root.attributes("-topmost", True)
        self.pointer = [0, 0]
        self.root.winfo_pointerxy = lambda: tuple(self.pointer)  # マウスの位置はテストで決める
        self.pump(800)

    def restart(self):
        """閉じて（設定を保存して）起動し直す。"""
        self.app._on_close()
        self.start(keep_size=True)

    def finish(self):
        """アプリを閉じ、結果を表示して終了する（すべて成功なら 0）。"""
        try:
            if self.root.winfo_exists():
                self.app._on_close()
        except tk.TclError:
            pass
        self.check("Tk のコールバックで例外なし", not self.tk_errors, "\n".join(self.tk_errors)[:2000])
        failed = self.report.failed()
        total = len(self.report.results)
        print(f"\n[{self.name}] {total - len(failed)}/{total} passed  ({time.time() - self.started:.1f}s)")
        print("作業フォルダー（画面の画像など）:", self.work)
        for s, n in failed:
            print("  FAIL:", s, "/", n)
        sys.exit(1 if failed else 0)

    # ---- 待つ・調べる -----------------------------------------------------------
    def pump(self, ms=300):
        """予約された処理が終わるまで（最大 ms ミリ秒）待つ（tests/tk_wait.py）。"""
        tk_pump(self.root, ms)

    def saved(self):
        with open(self.dp.settings_path, encoding="utf-8") as f:
            return json.load(f)

    def saved_world(self, path):
        """保存した設定の中の、path のワールドの記録（無ければ空の辞書）。"""
        for rec in self.saved()["worlds"].values():
            if fav_key(rec["path"]) == fav_key(path):
                return rec
        return {}

    def cards(self):
        return list(self.app.gallery.frame.winfo_children())

    @staticmethod
    def card_name(card):
        for w in iter_widgets(card):
            if w.winfo_class() == "Label" and w.cget("font") and w.cget("text") and not w.cget("image"):
                return w.cget("text")
        return None

    def card_by_name(self, name):
        return next(c for c in self.cards() if self.card_name(c) == name)

    def tree_names(self):
        tree = self.app.table.tree
        return [tree.item(i, "values")[1] for i in tree.get_children()]

    @staticmethod
    def center(w):
        return w.winfo_rootx() + w.winfo_width() // 2, w.winfo_rooty() + w.winfo_height() // 2

    def tip(self):
        """出ている吹き出しの文字（出ていなければ None）。"""
        win = self.app.tooltip._win
        return win.winfo_children()[0].cget("text") if win is not None and win.winfo_exists() else None

    def key(self, seq, widget=None):
        """キーを押す。Tk はキーをフォーカスのある部品へ送るので、先に送り先へフォーカスを合わせる。"""
        target = widget or self.root
        target.focus_force()
        self.pump(60)
        target.event_generate(seq, when="now")
        self.pump(80)

    def grab(self, widget):
        """部品の見えている画面を撮る。"""
        self.root.update()
        return ImageGrab.grab((widget.winfo_rootx(), widget.winfo_rooty(),
                               widget.winfo_rootx() + widget.winfo_width(),
                               widget.winfo_rooty() + widget.winfo_height()), all_screens=True)

    def center_color(self, widget):
        g = self.grab(widget).convert("RGB")
        return g.getpixel((g.width // 2, g.height // 2))

    def card_image(self, name):
        """名前のカードのサムネイルの部品。"""
        c = self.card_by_name(name)
        return [w for w in iter_widgets(c) if w.winfo_class() == "Label" and w.cget("image")][0]

    def shot(self, name):
        """ウィンドウを撮って作業フォルダーに残す。"""
        self.grab(self.root).save(os.path.join(self.work, name + ".png"))

    def image(self, name, size=(300, 300), color=(10, 200, 10)):
        """作業フォルダーに画像を作ってパスを返す。"""
        p = os.path.join(self.work, name)
        Image.new("RGB", size, color).save(p)
        return p


class REv:
    """右クリックの位置（メニューを開く場所）。"""
    x_root, y_root = 300, 300


_stubs = None
