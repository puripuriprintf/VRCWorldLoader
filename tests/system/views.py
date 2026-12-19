"""ワールドの表示：表示の大きさの切り替え・並び替え・お気に入り・右クリックメニュー。

    python tests/system/views.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from tests.system.harness import Env, REv  # noqa: E402
from vrcwl.constants import VIEW_LEVELS  # noqa: E402

env = Env("views")
app, root, pump, check, section = env.app, env.root, env.pump, env.check, env.section
WP, captured, cards, saved, tree_names = env.WP, env.stubs.captured, env.cards, env.saved, env.tree_names

section("表示の切り替え")
for level, key in enumerate(VIEW_LEVELS):
    def run(level=level, key=key):
        app._set_view_level(level)
        pump(500)
        if key == "details":
            check(f"[{key}] 表に5行", len(app.table.tree.get_children()) == 5)
            check(f"[{key}] 表が見えてギャラリーは隠れる",
                  app.table.wrap.winfo_ismapped() and not app.gallery.wrap.winfo_ismapped())
        else:
            check(f"[{key}] カード5枚", len(cards()) == 5)
            check(f"[{key}] ギャラリーが見えて表は隠れる",
                  app.gallery.wrap.winfo_ismapped() and not app.table.wrap.winfo_ismapped())
        check(f"[{key}] 表示の大きさを保存", saved()["view_level"] == level)
        env.shot(f"view_{key}")
    env.safely(f"表示 {key}", run)
app._set_view_level(1)
pump(400)


class Ev:
    def __init__(self, widget, delta):
        self.x_root = widget.winfo_rootx() + 20
        self.y_root = widget.winfo_rooty() + 20
        self.delta = delta


r = app.on_ctrl_wheel(Ev(app.world_area, -120))
pump(300)
check("Ctrl+ホイール下で1段小さく（小）", app.settings.view_level == 2 and r == "break")
for _ in range(3):
    app.on_ctrl_wheel(Ev(app.world_area, 120))
pump(300)
check("Ctrl+ホイール上で大きく、大より上には行かない", app.settings.view_level == 0)
check("ワールド表示の外では Ctrl+ホイールは効かない", app.on_ctrl_wheel(Ev(app.toolbar, -120)) is None
      and app.settings.view_level == 0)

section("並び替え・お気に入り")
app._set_view_level(4)
pump(400)
check("名前順（昇順）", tree_names() == ["Alpha", "Bravo", "Charlie", "Delta", "Echo"], tree_names())
app._toggle_sort_direction()
pump(300)
check("降順に切り替え", tree_names()[0] == "Echo" and saved()["sort_desc"] is True)
app._toggle_sort_direction()
app.apply_sort("size")
pump(300)
check("サイズ順に切り替えると大きい順から", tree_names()[0] == "Echo" and saved()["sort_key"] == "size"
      and saved()["sort_desc"] is True)
app.apply_sort("size", toggle_same=True)
pump(300)
check("同じ見出しをもう一度で逆順", tree_names()[0] == "Alpha")
app.apply_sort("name")
pump(300)
check("名前順に戻すと昇順", tree_names()[0] == "Alpha" and saved()["sort_desc"] is False)
app._choose_sort()
pump(200)
check("並び替えの候補は5つ・選択中に印", len(captured[-1]) == 5 and
      [i["checked"] for i in captured[-1]] == [True, False, False, False, False])
app.popup.close()
tree = app.table.tree
iid = tree.get_children()[2]  # Charlie
x, y, w, h = tree.bbox(iid, "#1")
tree.event_generate("<Button-1>", x=x + w // 2, y=y + h // 2)
pump(300)
check("★の列のクリックでお気に入り→一番上へ", tree_names()[0] == "Charlie"
      and env.saved_world(WP[2]).get("favorite") is True)
check("お気に入りは★表示", tree.item(tree.get_children()[0], "values")[0] == "★")
app.toggle_favorite(WP[2])
pump(300)
check("もう一度でお気に入り解除", tree_names()[2] == "Charlie" and not env.saved_world(WP[2]))
heading_cmds = {c: tree.heading(c, "command") for c in ("name", "size", "memo")}
check("並び替えできる列の見出しはクリックできる・メモ列はできない",
      heading_cmds["name"] and heading_cmds["size"] and not heading_cmds["memo"])
check("並び替え中の見出しに ▲", tree.heading("name", "text").endswith("▲"))

section("右クリックメニュー")
captured.clear()
app.show_context_menu(REv(), WP[0])
pump(200)
items = [i for i in captured[-1] if not i.get("sep")]
labels = [i["label"] for i in items]
check("メニューの項目", labels == [app.t("ctx_launch"), app.t("ctx_fav_add"), app.t("ctx_memo_add"),
                                   app.t("ctx_thumb_set"), app.t("ctx_thumb_reset"),
                                   app.t("ctx_thumb_refetch"), app.t("ctx_reveal")], labels)
check("サムネイル未設定ならリセットは押せない", items[4].get("enabled") is False)
app.popup.close()
items[1]["command"]()
pump(200)
check("メニューからお気に入りに入れる", app.is_favorite(WP[0]))
app.show_context_menu(REv(), WP[0])
pump(200)
check("お気に入りのワールドは「お気に入りから外す」", app.t("ctx_fav_remove") in
      [i["label"] for i in captured[-1]])
app.popup.close()
app.toggle_favorite(WP[0])
pump(300)  # 作り直しを済ませてから
iid = tree.get_children()[1]
x, y, w, h = tree.bbox(iid, "#2")
captured.clear()
tree.event_generate("<Button-3>", x=x + 5, y=y + 5, rootx=300, rooty=300)
pump(200)
check("表の右クリックで、その行を選んでメニュー", captured and tree.selection() == (iid,))
app.popup.close()
env.finish()
