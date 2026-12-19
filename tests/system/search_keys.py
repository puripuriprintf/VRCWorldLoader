"""検索・キーボード操作・再読み込み（F5）と、右クリックの「エクスプローラーで表示」「取り直す」。
検索の一致の判定そのものは tests/unit/test_utils.py。

    python tests/system/search_keys.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from PIL import Image  # noqa: E402

from tests.system.harness import Env, REv, iter_widgets  # noqa: E402
from vrcwl.constants import VIEW_LEVELS  # noqa: E402

NAMES = ["Alpha Room", "Bravo_Cafe", "Charlie", "Delta Night", os.path.join("sub", "Echo Cafe"),
         "Foxtrot", "Golf", "Hotel"]
env = Env("search_keys", worlds=NAMES, settings={"view_level": 1}, size=(1300, 800))
app, root, pump, check, section = env.app, env.root, env.pump, env.check, env.section
WP, worlds_dir, cards, key = env.WP, env.worlds_dir, env.cards, env.key
launched, revealed, lookups, captured = (env.stubs.launched, env.stubs.revealed, env.stubs.lookups,
                                         env.stubs.captured)
app.set_memo(WP[2], "友達と行く")
pump(300)


def selected_cards():
    return [c for c in cards() if getattr(c, "selected", False)]


def labels_text():
    return [w.cget("text") for w in iter_widgets(app.gallery.frame) if w.winfo_class() == "Label"]


section("はじめの表示")
root.focus_force()
pump(200)
check("検索欄と再読み込みボタンがある", app.search_entry is not None
      and app.search_entry.winfo_ismapped() and app.refresh_button.winfo_ismapped())
check("空の検索欄には説明を出す", any(
    w.winfo_class() == "Label" and w.cget("text") == app.t("search_placeholder")
    and w.winfo_ismapped() for w in iter_widgets(app.search_entry)))
check("初めは8件", len(cards()) == 8 and app.count_label.cget("text") == app.t("count", n=8))

section("検索")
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

section("キーボード操作")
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

section("再読み込み")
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

section("右クリックの追加項目")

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

env.finish()
