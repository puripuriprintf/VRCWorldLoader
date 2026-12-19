"""メモ：メモ画面での編集・保存・削除と、表のメモ列。吹き出しは tooltip.py。

    python tests/system/memo.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from tests.system.harness import Env, REv, appmod, iter_widgets  # noqa: E402
from vrcwl.ui import memo_dialog  # noqa: E402

env = Env("memo", settings={"view_level": 4})
app, root, pump, check, section = env.app, env.root, env.pump, env.check, env.section
WP, captured, saved_world = env.WP, env.stubs.captured, env.saved_world
tree = app.table.tree
opened = []
RealDialog = memo_dialog.MemoDialog


class SpyDialog(RealDialog):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        opened.append(self)


appmod.MemoDialog = SpyDialog

section("メモ画面")
app.edit_memo(WP[0])
pump(300)
dlg = opened[-1]
check("メモ画面が開く・ワールド名を表示", dlg.win.winfo_exists() and any(
    w.winfo_class() == "Label" and w.cget("text") == "Alpha" for w in iter_widgets(dlg.win)))
dlg.text.insert("end", "  一行目\n二行目  ")
dlg.text.focus_force()  # キーはフォーカスのある部品へ届くので、先に合わせる
pump(100)
dlg.text.event_generate("<Control-Return>")
pump(300)
check("Ctrl+Enter で保存（前後の空白は除く）", app.get_memo(WP[0]) == "一行目\n二行目"
      and not dlg.win.winfo_exists())
check("メモを設定ファイルへ保存", saved_world(WP[0]).get("memo") == "一行目\n二行目")
check("保存のお知らせ", app.status.cget("text") == app.t("status_memo_set", name="Alpha"))
check("表のメモ列は改行を空白にして1行", tree.item(tree.get_children()[0], "values")[2] == "一行目 二行目")
app.edit_memo(WP[0])
pump(300)
dlg = opened[-1]
check("開き直すと今のメモが入っている", dlg.text.get("1.0", "end-1c") == "一行目\n二行目")
dlg.text.insert("end", "追記")
dlg.win.focus_force()
pump(100)
dlg.win.event_generate("<Escape>")
pump(200)
check("Esc でキャンセル（変わらない）", app.get_memo(WP[0]) == "一行目\n二行目" and not dlg.win.winfo_exists())
app.edit_memo(WP[0])
pump(300)
dlg = opened[-1]
dlg.text.delete("1.0", "end")
dlg._save()
pump(300)
check("空で保存すると削除", app.get_memo(WP[0]) == "" and "memo" not in saved_world(WP[0]))
check("削除のお知らせ", app.status.cget("text") == app.t("status_memo_removed", name="Alpha"))

section("右クリックメニュー")
captured.clear()
app.show_context_menu(REv(), WP[1])
check("メモが無ければ「メモを追加…」", app.t("ctx_memo_add") in [i["label"] for i in captured[-1]])
app.popup.close()
app.set_memo(WP[1], "短いメモ")
pump(300)
app.show_context_menu(REv(), WP[1])
check("メモがあれば「メモを編集…」", app.t("ctx_memo_edit") in [i["label"] for i in captured[-1]])
app.popup.close()
appmod.MemoDialog = RealDialog
env.finish()
