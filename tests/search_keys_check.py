"""検索・再読み込み・右クリックの追加項目・キーボード操作・VRC Search の改善のテスト。

    python tests/search_keys_check.py

- 自分の設定・キャッシュ（ドキュメント\\VRCWorldLoader）には触れない（一時フォルダーを使う）
- VRChat は起動しない・エクスプローラーも開かない・ネットワークには出ない（差し替える）
- 実行中はウィンドウの上に何も重ねないこと（キーボードのフォーカスを使う項目がある）
- すべて成功なら終了コード 0
"""
import io
import json
import os
import sys
import tempfile
import time
import tkinter as tk
import traceback
import urllib.error

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = tempfile.mkdtemp(prefix="vrcwl_search_keys_check_")
sys.path.insert(0, REPO)

from PIL import Image  # noqa: E402

import vrcwl.app as appmod  # noqa: E402
import vrcwl.thumbnails as thumbmod  # noqa: E402
from vrcwl.constants import API_MISS_RETRY_SECONDS, VIEW_LEVELS  # noqa: E402
from vrcwl.paths import DataPaths  # noqa: E402
from vrcwl.thumbnails import ThumbnailLookup, ThumbnailStore  # noqa: E402
from vrcwl.ui.graphics import iter_widgets  # noqa: E402
from vrcwl.utils import search_terms, world_matches  # noqa: E402
from tests.monitor import place  # noqa: E402

results = []


def check(name, ok, detail=""):
    results.append((name, bool(ok)))
    print(("PASS " if ok else "FAIL ") + name + ("" if ok or detail == "" else f"  [{detail}]"))


# =====================================================================================
# A. 検索の一致判定
# =====================================================================================
print("\n=== A1 検索の一致判定 ===")
check("語が無ければすべて一致", world_matches(search_terms("   "), "Alpha"))
check("大文字・小文字を区別しない", world_matches(search_terms("ALPHA"), "alpha_room"))
check("全角・半角を区別しない", world_matches(search_terms("ＡＬＰＨＡ"), "Alpha"))
check("全角の空白でも区切る", search_terms("夜　カフェ") == ["夜", "カフェ"])
check("すべての語を含むときだけ一致",
      world_matches(search_terms("sunset night"), "Sunset_Cafe-Night")
      and not world_matches(search_terms("sunset morning"), "Sunset_Cafe-Night"))
check("メモも探す", world_matches(search_terms("友達"), "Alpha", "友達と行く"))
check("名前とメモにまたがる語でも一致", world_matches(search_terms("alpha 友達"), "Alpha", "友達と行く"))
check("ワールド名の一部でも一致", world_matches(search_terms("ph"), "Alpha"))

# =====================================================================================
# A2. VRC Search（ネットワークは差し替え）
# =====================================================================================
print("\n=== A2 VRC Search ===")
png = io.BytesIO()
Image.new("RGB", (64, 36), "green").save(png, "PNG")
PNG = png.getvalue()
calls = []
responses = {}


class FakeResp:
    def __init__(self, body):
        self.body = body

    def read(self):
        return self.body

    def info(self):
        return {}

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def fake_urlopen(req, timeout=None):
    url = req.full_url
    calls.append(url)
    for prefix, body in responses.items():
        if url.startswith(prefix):
            if isinstance(body, Exception):
                raise body
            return body() if callable(body) else body
    raise OSError("unexpected url " + url)


thumbmod.urllib.request.urlopen = fake_urlopen
API = thumbmod.VRC_SEARCH_API
cache = os.path.join(WORK, "cache")
tdir = os.path.join(WORK, "tworlds")
os.makedirs(tdir)


def world(name):
    path = os.path.join(tdir, name + ".vrcw")
    open(path, "wb").close()
    return path


store = ThumbnailStore(cache)
w_fuzzy = world("Sunset Cafe")
responses = {API + "/worlds/search": lambda: FakeResp(json.dumps({"items": [
    {"name": "Sunset Cafe Remastered", "thumbnail": "https://img.example/other.png"}]}).encode()),
    "https://img.example/": FakeResp(PNG)}
calls.clear()
check("名前が完全に一致しない候補は使わない", store.fetch_from_api(w_fuzzy) is None)
check("違う候補の画像は取りにいかない", not any(u.startswith("https://img.example/") for u in calls), calls)
check("見つからなかったことを記録する", store.recently_missed(w_fuzzy))
check("記録したワールドは探す対象にしない", not store.needs_lookup(w_fuzzy))
check("記録はファイルに残り、作り直しても引き継ぐ",
      os.path.isfile(store.misses_path) and ThumbnailStore(cache).recently_missed(w_fuzzy))
check("期限を過ぎたら、また探す対象にする",
      not store.recently_missed(w_fuzzy, now=time.time() + API_MISS_RETRY_SECONDS + 1))

w_none = world("Nothing Here")
responses = {API + "/worlds/search": FakeResp(b'{"items": []}')}
check("検索結果が空なら記録する", store.fetch_from_api(w_none) is None and store.recently_missed(w_none))

w_net = world("Network Down")
responses = {API: OSError("network down")}
check("通信エラーは記録しない（次の起動で探し直す）",
      store.fetch_from_api(w_net) is None and not store.recently_missed(w_net)
      and store.needs_lookup(w_net))
responses = {API + "/worlds/search": FakeResp(b"<html>")}
check("壊れた応答は記録しない", store.fetch_from_api(w_net) is None and not store.recently_missed(w_net))
responses = {API + "/worlds/search": FakeResp(b'{"unexpected": 1}')}
check("想定外の形の応答は記録しない",
      store.fetch_from_api(w_net) is None and not store.recently_missed(w_net))
responses = {API + "/worlds/search": FakeResp(json.dumps({"items": [
    {"name": "Network Down", "thumbnail": "https://img.example/x.png"}]}).encode()),
    "https://img.example/x.png": OSError("image down")}
check("画像の取得に失敗したときも記録しない",
      store.fetch_from_api(w_net) is None and not store.recently_missed(w_net))

w_id404 = world("Gone_wrld_11111111-aaaa")
responses = {API + "/worlds/wrld_": urllib.error.HTTPError(API, 404, "Not Found", {}, None)}
check("ID のワールドが 404 なら記録する",
      store.fetch_from_api(w_id404) is None and store.recently_missed(w_id404))
w_id500 = world("Busy_wrld_22222222-bbbb")
responses = {API + "/worlds/wrld_": urllib.error.HTTPError(API, 500, "Server Error", {}, None)}
check("ID の問い合わせが 500 なら記録しない",
      store.fetch_from_api(w_id500) is None and not store.recently_missed(w_id500))

responses = {API + "/worlds/search": FakeResp(json.dumps({"items": [
    {"name": "Sunset Cafe", "thumbnail": "https://img.example/ok.png"}]}).encode()),
    "https://img.example/ok.png": FakeResp(PNG)}
store.clear_missed(w_fuzzy)
got = store.fetch_from_api(w_fuzzy)
check("完全に一致すれば画像を保存", got and os.path.isfile(got))
store.mark_missed(w_fuzzy)
store.forget_api(w_fuzzy)
check("取り直し：画像と記録の両方を消す",
      not os.path.isfile(store.api_cache_path(w_fuzzy)) and not store.recently_missed(w_fuzzy)
      and store.needs_lookup(w_fuzzy))

Image.new("RGB", (16, 9), "red").save(os.path.join(tdir, "Local Image.png"))
w_local = world("Local Image")
check("隣に画像があるワールドは has_local_or_custom", store.has_local_or_custom(w_local)
      and not store.has_local_or_custom(w_net))

# =====================================================================================
# A3. 裏で順番に探す（探している途中に足す）
# =====================================================================================
print("\n=== A3 裏で順番に探す ===")
thumbmod.API_MIN_INTERVAL = 0
lk_store = ThumbnailStore(os.path.join(WORK, "lkcache"))
gate = []
fetched = []


def slow_fetch(path):
    while not gate:
        time.sleep(0.01)
    fetched.append(path)
    return path.endswith("Network Down.vrcw")


lk_store.fetch_from_api = slow_fetch
queue = []
lookup = ThumbnailLookup(lk_store, queue.append)
events = {"start": [], "found": 0, "finish": []}


def on_found():
    events["found"] += 1


lookup.start([w_net, w_none], on_start=events["start"].append, on_found=on_found,
             on_finish=events["finish"].append)
time.sleep(0.1)
lookup.start([w_net, w_none, w_id500, w_id500], on_start=events["start"].append,
             on_found=on_found, on_finish=events["finish"].append)
check("途中で足すときは、並んでいないものだけ（重複も足さない）", events["start"] == [2, 2], events["start"])
gate.append(1)
deadline = time.time() + 5
while time.time() < deadline and not events["finish"]:
    for fn in list(queue):
        queue.remove(fn)
        fn()
    time.sleep(0.02)
check("足したものも順番に探す", fetched == [w_net, w_none, w_id500], fetched)
check("終わりは1回だけ知らせる", events["finish"] == [1] and not lookup.running, events)
lookup.start([w_local], on_start=events["start"].append, on_found=None, on_finish=None)
check("探す対象が無ければ始めない", events["start"] == [2, 2] and not lookup.running)

# =====================================================================================
# B. 画面（実アプリを一時フォルダーで起動）
# =====================================================================================
print("\n=== B0 起動 ===")
data_dir = os.path.join(WORK, "appdata")
worlds_dir = os.path.join(WORK, "worlds")
os.makedirs(os.path.join(worlds_dir, "sub"))
NAMES = ["Alpha Room", "Bravo_Cafe", "Charlie", "Delta Night", os.path.join("sub", "Echo Cafe"),
         "Foxtrot", "Golf", "Hotel"]
WP = []
for name in NAMES:
    p = os.path.join(worlds_dir, name + ".vrcw")
    open(p, "wb").close()
    WP.append(p)
fake_exe = os.path.join(WORK, "VRChat.exe")
open(fake_exe, "wb").close()

launched = []
appmod.VRChatLauncher.start = staticmethod(lambda a: launched.append(a))
appmod.apply_resolution_to_registry = lambda cfg: (True, "")
appmod.is_vrchat_running = lambda: False
revealed = []
appmod.reveal_in_explorer = lambda p: (revealed.append(p), os.path.isfile(p))[1]
lookups = []
ThumbnailLookup.start = lambda self, worlds, **k: lookups.append(list(worlds))
captured = []
RealOpen = appmod.PopupMenu.open


def spy_open(self, items, **k):
    captured.append(items)
    return RealOpen(self, items, **k)


appmod.PopupMenu.open = spy_open

dp = DataPaths(data_dir)
os.makedirs(data_dir, exist_ok=True)
with open(dp.settings_path, "w", encoding="utf-8") as f:
    json.dump({"search_dir": worlds_dir, "language": "ja", "view_level": 1, "game_exe": fake_exe,
               "memos": {os.path.normcase(os.path.normpath(WP[2])): "友達と行く"}}, f)

tk_errors = []
root = tk.Tk()
root.report_callback_exception = lambda et, ev, tb: tk_errors.append(
    "".join(traceback.format_exception(et, ev, tb, limit=4)))
app = appmod.VRChatWorldLoader(root, dp)
place(root, 1300, 800)  # 出すモニターは VRCWL_TEST_MONITOR で選べる
root.attributes("-topmost", True)


def pump(ms=300):
    end = time.time() + ms / 1000
    while time.time() < end:
        root.update()
        time.sleep(0.01)


def cards():
    return list(app.gallery.frame.winfo_children())


def selected_cards():
    return [c for c in cards() if getattr(c, "selected", False)]


def labels_text():
    return [w.cget("text") for w in iter_widgets(app.gallery.frame) if w.winfo_class() == "Label"]


def key(seq, widget=None):
    """キーを押す。Tk はキーをフォーカスのある部品へ送るので、先に送り先へフォーカスを合わせる
    （テスト中にフォーカスがずれて、検索欄などに届いてしまうのを防ぐ）。"""
    target = widget or root
    target.focus_force()
    pump(60)
    target.event_generate(seq, when="now")
    pump(80)


pump(800)
root.focus_force()
pump(200)
check("検索欄と再読み込みボタンがある", app.search_entry is not None
      and app.search_entry.winfo_ismapped() and app.refresh_button.winfo_ismapped())
check("空の検索欄には説明を出す", any(
    w.winfo_class() == "Label" and w.cget("text") == app.t("search_placeholder")
    and w.winfo_ismapped() for w in iter_widgets(app.search_entry)))
check("初めは8件", len(cards()) == 8 and app.count_label.cget("text") == app.t("count", n=8))

# =====================================================================================
print("\n=== B1 検索 ===")
app.filter_var.set("cafe")
pump(400)
check("名前で絞り込む", len(cards()) == 2, len(cards()))
check("件数は「表示 / 全体」", app.count_label.cget("text") == app.t("count_filtered", shown=2, n=8),
      app.count_label.cget("text"))
check("クリアのボタンが出る", app.search_clear.winfo_ismapped())
app.filter_var.set("友達")
pump(400)
check("メモでも絞り込む", app.visible_items == [WP[2]], app.visible_items)
app.filter_var.set("zzz")
pump(400)
check("一致しなければ案内を出す", app.t("no_match") in labels_text())
app._set_view_level(VIEW_LEVELS.index("details"))
app.filter_var.set("ｃａｆｅ")  # 全角
pump(400)
check("詳細表示でも絞り込む（全角でも）", len(app.table.tree.get_children()) == 2)
app._set_view_level(1)
pump(300)
app.search_entry.focus_force()
pump(100)
key("<Escape>", app.search_entry)
pump(300)
check("Esc で検索をクリア", app.filter_var.get() == "" and len(cards()) == 8
      and app.count_label.cget("text") == app.t("count", n=8))
check("クリアするとクリアのボタンは消える", not app.search_clear.winfo_ismapped())
app.filter_var.set("delta")
pump(300)
app.set_theme("dark_ocean")
pump(600)
check("テーマを変えても検索の文字と絞り込みは残る",
      app.filter_var.get() == "delta" and len(cards()) == 1 and app.search_entry.get() == "delta")
app.filter_var.set("")
pump(300)

# =====================================================================================
print("\n=== B2 キーボード操作 ===")
root.focus_force()
pump(100)
key("<Control-f>")
check("Ctrl+F で検索欄へ", root.focus_get() is app.search_entry)
app.search_entry.insert("end", "a")
pump(300)
key("<Down>", app.search_entry)
pump(200)
check("検索欄で ↓ を押すと結果の先頭を選ぶ",
      app.selected == app.visible_items[0] and root.focus_get() is not app.search_entry)
check("選んだカードは強調される", len(selected_cards()) == 1)
app.filter_var.set("")
pump(400)
app.select_world(app.visible_items[0], focus=True)
pump(100)
cols = app.gallery.columns
key("<Right>")
check("→ で次へ", app.selected == app.visible_items[1])
key("<Left>")
check("← で前へ", app.selected == app.visible_items[0])
key("<Left>")
check("先頭で ← を押しても動かない", app.selected == app.visible_items[0])
key("<Down>")
check("↓ で下の段へ", app.selected == app.visible_items[min(cols, 7)], (cols, app.selected))
key("<Up>")
check("↑ で上の段へ", app.selected == app.visible_items[0])
key("<End>")
check("End で最後へ", app.selected == app.visible_items[-1])
key("<Home>")
check("Home で先頭へ", app.selected == app.visible_items[0])
check("強調されるのは選んだカードだけ", len(selected_cards()) == 1)
launched.clear()
key("<Return>")
check("Enter で選んだワールドを起動", len(launched) == 1 and app.visible_items[0].replace(
    "\\", "/").split("/")[-1].replace(" ", "%20") in launched[0][-1], launched)

# 小さい表示でたくさん並べ、↓ で下へ行くとスクロールして見える
app._set_view_level(0)
root.geometry("1300x600")
pump(600)
app.select_world(app.visible_items[0], focus=True)
key("<End>")
pump(300)
card = app.gallery._cards[app.selected]
top = app.gallery.canvas.canvasy(0)
check("見えない所へ移るとスクロールして見せる",
      card.winfo_y() >= top and card.winfo_y() + card.winfo_height() <= top + app.gallery.canvas.winfo_height(),
      (card.winfo_y(), top))
root.geometry("1300x800")
app._set_view_level(1)
pump(500)

# クリックで選ぶ
target = cards()[3]
target.inner.event_generate("<ButtonPress-1>", when="now")
pump(100)
check("クリックでカードを選ぶ", app.selected == app.visible_items[3] and target.selected)

# 再描画（お気に入りの切り替え）しても選択は残る
app.toggle_favorite(app.visible_items[3])
pump(400)
check("並べ直しても選択は残る", len(selected_cards()) == 1 and app.selected == WP[3])
app.toggle_favorite(WP[3])
pump(400)

# メニューキー
captured.clear()
key("<Shift-F10>")
pump(200)
# 開いたメニューは、ほかのウィンドウがフォーカスを取ると閉じるので、開いた記録で確かめる
check("Shift+F10 で選んだワールドのメニュー", len(captured) == 1 and any(
    i.get("label") == app.t("ctx_launch") for i in captured[-1]))
app.popup.close()
pump(200)

# 設定パネルを開いている間は反応しない
app.settings_panel.open()
pump(500)
before = app.selected
launched.clear()
key("<Right>")
key("<Return>")
check("設定パネルを開いている間はキーで動かない", app.selected == before and not launched)
app.settings_panel.close()
pump(500)

# 詳細表示：矢印で表へ移り、以降は表が扱う
app._set_view_level(VIEW_LEVELS.index("details"))
pump(400)
tree = app.table.tree
root.focus_force()
pump(100)
key("<Down>")
check("詳細表示：矢印で表へ移り、選択中の行を選ぶ",
      root.focus_get() is tree and tree.selection()
      and app.table._paths[tree.selection()[0]] == app.selected)
launched.clear()
key("<Return>", tree)
check("詳細表示：Enter は1回だけ起動", len(launched) == 1, len(launched))
app._set_view_level(1)
pump(400)

# =====================================================================================
print("\n=== B3 再読み込み ===")
new_path = os.path.join(worlds_dir, "India.vrcw")
open(new_path, "wb").close()
os.remove(WP[7])
lookups.clear()
root.focus_force()
pump(100)
key("<F5>")
pump(400)
check("F5 で読み込み直す（増えた・消えたワールドを反映）",
      new_path in app.library.worlds and WP[7] not in app.library.worlds and len(cards()) == 8)
check("再読み込みでサムネイル検索も呼ぶ", lookups and new_path in lookups[-1])
check("ステータスに件数", app.status.cget("text") == app.t("status_rescanned", n=8),
      app.status.cget("text"))
open(WP[7], "wb").close()
app.refresh_button.event_generate("<ButtonPress-1>", x=5, y=5, when="now")
app.refresh_button.event_generate("<ButtonRelease-1>", x=5, y=5, when="now")
pump(400)
check("再読み込みボタンでも読み込み直す", WP[7] in app.library.worlds and len(cards()) == 9)
app.search_entry.focus_force()
pump(100)
key("<F5>", app.search_entry)
check("検索欄にいても F5 は効く", app.status.cget("text") == app.t("status_rescanned", n=9))
root.focus_force()

# =====================================================================================
print("\n=== B4 右クリックの追加項目 ===")


class REv:
    x_root, y_root = 300, 300


captured.clear()
app.show_context_menu(REv(), WP[0])
pump(200)
items = {i["label"]: i for i in captured[-1] if not i.get("sep")}
app.popup.close()
pump(100)
items[app.t("ctx_reveal")]["command"]()
check("エクスプローラーで表示", revealed == [WP[0]])
missing = os.path.join(worlds_dir, "Missing.vrcw")
app.reveal_world(missing)
check("ファイルが無いとステータスで知らせる",
      app.status.cget("text") == app.t("status_reveal_missing", name="Missing.vrcw"))

check("画像の無いワールドは「取り直す」を押せる", items[app.t("ctx_thumb_refetch")].get("enabled") is True)
api_img = app.thumbnails.api_cache_path(WP[0])
Image.new("RGB", (16, 9), "blue").save(api_img, "JPEG")
app.thumbnails.mark_missed(WP[1])
lookups.clear()
items[app.t("ctx_thumb_refetch")]["command"]()
pump(200)
check("取り直し：VRC Search の画像を消して探し直す",
      not os.path.isfile(api_img) and lookups == [[WP[0]]])
Image.new("RGB", (16, 9), "red").save(os.path.join(worlds_dir, "Golf.png"))
captured.clear()
app.show_context_menu(REv(), WP[6])
pump(200)
items = {i["label"]: i for i in captured[-1] if not i.get("sep")}
app.popup.close()
check("隣に画像があるワールドは「取り直す」を押せない",
      items[app.t("ctx_thumb_refetch")].get("enabled") is False)

pump(200)
app._on_close()
check("Tk のコールバックで例外なし", not tk_errors, "\n".join(tk_errors)[:2000])

# =====================================================================================
failed = [n for n, ok in results if not ok]
print(f"\n{len(results) - len(failed)}/{len(results)} passed")
print("作業フォルダー:", WORK)
for n in failed:
    print("  FAIL:", n)
sys.exit(1 if failed else 0)
