"""設定パネル：検索フォルダー（追加・外す・見つからない）・一般タブ・解像度タブ・閉じ方。
テーマ・言語・UI の大きさは appearance.py。

    python tests/system/settings_panel.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from tests.system.harness import Env, iter_widgets  # noqa: E402
from vrcwl.ui.widgets import ToggleSwitch  # noqa: E402

env = Env("settings_panel")
app, root, pump, check, section = env.app, env.root, env.pump, env.check, env.section
stubs, saved, worlds_dir, fake_exe, WORK = env.stubs, env.saved, env.worlds_dir, env.fake_exe, env.work
panel = app.settings_panel


def entries():
    return [w for w in iter_widgets(panel.win) if w.winfo_class() == "Entry"]


def folder_labels():
    return [w.cget("text") for w in iter_widgets(panel.win)
            if w.winfo_class() == "Label" and w.cget("bg") == app.ui.T["FIELD"]]


def buttons(text):
    return [w for w in iter_widgets(panel.win) if w.__class__.__name__ == "RoundButton"
            and getattr(w, "_text", None) == text]


def toggles():
    return [w for w in iter_widgets(panel.win) if isinstance(w, ToggleSwitch)]


section("一般タブ")
panel.open()
pump(500)
check("開く", panel.is_open and panel.win.winfo_ismapped())
env.shot("general")
ents = entries()
check("一般タブ：入力欄2つ（exe・引数）", len(ents) == 2, len(ents))
check("一般タブ：今の値が入っている", ents and ents[0].get() == fake_exe)
ts = toggles()
check("一般タブ：更新のお知らせのスイッチ", len(ts) == 1)
if ts:
    ts[0]._toggle()
    pump(200)
    check("更新のお知らせを切ると保存", saved()["check_updates"] is False)
    ts[0]._toggle()
    pump(200)
    check("更新のお知らせを入れると保存", saved()["check_updates"] is True)
ents = entries()
ents[0].delete(0, "end")
ents[0].insert(0, os.path.join(WORK, "nope.exe"))
panel.run_commits()
check("存在しない VRChat.exe は確定しない", app.settings.game_exe == fake_exe)
ents[1].delete(0, "end")
ents[1].insert(0, "  --fps=72  ")
panel.run_commits()
check("起動引数を保存（前後の空白は除く）", saved()["launch_args"] == "--fps=72")
ents[1].delete(0, "end")
panel.run_commits()

section("検索フォルダー")
check("検索フォルダーの一覧に今のフォルダー", folder_labels() == [worlds_dir], folder_labels())
check("フォルダーが 1 つなら外すボタンは無い", not panel.folder_remove_buttons)
new_dir = os.path.join(WORK, "worlds2")
os.makedirs(new_dir)
for n in ("X1", "X2"):
    open(os.path.join(new_dir, n + ".vrcw"), "wb").close()
add = buttons(app.t("folder_add"))
check("「フォルダーを追加」ボタンがある", len(add) == 1)
stubs.file_answer[0] = new_dir.replace("\\", "/")  # ダイアログは / 区切りで返す
add[0]._cmd()
pump(400)
check("フォルダーを追加すると両方を探す", app.settings.search_dirs == [worlds_dir, new_dir]
      and len(app.library.worlds) == 7 and saved()["search_dirs"] == [worlds_dir, new_dir],
      app.settings.search_dirs)
check("追加すると一覧に 2 行・外すボタン 2 つ", folder_labels() == [worlds_dir, new_dir]
      and len(panel.folder_remove_buttons) == 2, folder_labels())
check("追加のお知らせ", new_dir in app.status_text)
stubs.file_answer[0] = os.path.join(new_dir, "")
buttons(app.t("folder_add"))[0]._cmd()
pump(200)
check("同じフォルダーは追加しない", app.settings.search_dirs == [worlds_dir, new_dir]
      and app.status_text == app.t("status_folder_exists", name=new_dir))
sub_dir = os.path.join(worlds_dir, "inner")
os.makedirs(sub_dir)
check("登録済みフォルダーの中のフォルダーも追加しない", app.add_search_dir(sub_dir) is False
      and len(app.settings.search_dirs) == 2)
os.rmdir(sub_dir)
gone_dir = os.path.join(WORK, "gone_later")
os.makedirs(gone_dir)
app.add_search_dir(gone_dir)
os.rmdir(gone_dir)
app.rescan()
pump(400)
check("見つからない検索フォルダーをお知らせ", gone_dir in app.status_text, app.status_text)
check("見つからないフォルダーは一覧に印", any(gone_dir in t and app.t("folder_not_found") in t
                                            for t in folder_labels()), folder_labels())
panel.folder_remove_buttons[2]._cmd()
pump(300)
check("外すボタンで検索フォルダーから外す", app.settings.search_dirs == [worlds_dir, new_dir]
      and len(app.library.worlds) == 7)
panel.folder_remove_buttons[1]._cmd()
pump(300)
check("外すと探し直す", app.settings.search_dirs == [worlds_dir] and len(app.library.worlds) == 5
      and saved()["search_dirs"] == [worlds_dir])
check("最後の 1 つは外せない", app.remove_search_dir(worlds_dir) is False
      and app.settings.search_dirs == [worlds_dir])

section("タブの切り替え")
widths = {panel.win.winfo_width()}
for tab in ("resolution", "appearance", "general"):
    panel._set_tab(tab)
    pump(300)
    check(f"タブ {tab} に切り替え", panel.tab == tab and panel.is_open)
    widths.add(panel.win.winfo_width())
    if tab != "general":
        env.shot(tab)
check("タブを切り替えてもパネルの幅は同じ", len(widths) == 1, widths)

section("解像度タブ")
panel._set_tab("resolution")
pump(300)
ts = toggles()
check("解像度タブ：スイッチ2つ", len(ts) == 2)
mode_now = panel.res_mode_view
ts[0]._toggle()
check("解像度：有効スイッチを保存", saved()["resolution"][mode_now]["enabled"] is True)
ts[0]._toggle()
stubs.captured.clear()
preset_btn = [w for w in iter_widgets(panel.win) if w.__class__.__name__ == "RoundButton"
              and "▾" in str(getattr(w, "_text", ""))]
if preset_btn:
    preset_btn[0]._cmd()
    pump(200)
    item = [i for i in stubs.captured[-1] if "1080p" in i["label"]][0]
    app.popup.close()
    item["command"]()
    pump(200)
    check("解像度：プリセットで幅・高さを設定", saved()["resolution"][mode_now]["width"] == 1920
          and saved()["resolution"][mode_now]["height"] == 1080)
else:
    check("解像度：プリセットのボタンが見つかる", False)
ents = entries()
check("解像度：入力欄5つ（幅・高さ・モニター・X・Y）", len(ents) == 5, len(ents))
ents[0].delete(0, "end")
ents[0].insert(0, "abc")
panel.run_commits()
check("解像度：数字以外は確定しない", app.settings.resolution[mode_now]["width"] == 1920)
ents[0].delete(0, "end")
ents[0].insert(0, "99999")
panel.run_commits()
check("解像度：範囲外は確定しない", app.settings.resolution[mode_now]["width"] == 1920)
ents[3].delete(0, "end")
ents[3].insert(0, "-200")
panel.run_commits()
check("解像度：負の位置を保存", saved()["resolution"][mode_now]["pos_x"] == -200)
ents[3].delete(0, "end")
panel.run_commits()
check("解像度：空にすると位置の指定なし", saved()["resolution"][mode_now]["pos_x"] is None)
other = "desktop" if mode_now == "vr" else "vr"
panel._set_res_mode(other)
pump(300)
check("解像度：もう一方のモードは別の設定を表示", panel.res_mode_view == other
      and entries()[0].get() == str(app.settings.resolution[other]["width"])
      and app.settings.resolution[other]["width"] != app.settings.resolution[mode_now]["width"],
      (entries()[0].get(), app.settings.resolution[other]["width"]))

section("閉じ方")
panel.close()
pump(500)
check("閉じる", not panel.is_open)
panel.open()
pump(400)
panel.win.event_generate("<ButtonPress-1>", x=-50, y=10, rootx=root.winfo_rootx() + 30,
                         rooty=root.winfo_rooty() + 300)
pump(400)
check("パネルの外をクリックで閉じる", not panel.is_open)
panel.open()
pump(400)
root.focus_force()  # Tk はキーをフォーカスのある部品へ送るので、先に合わせておく
pump(100)
root.event_generate("<Escape>")
pump(400)
check("Esc で閉じる", not panel.is_open)
env.finish()
