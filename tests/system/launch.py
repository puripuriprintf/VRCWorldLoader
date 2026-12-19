"""VRChat の起動：モード・プロファイル・追加の引数・最終起動・解像度の書き込み・エラー。
VRChat は起動せず、レジストリにも書かない（差し替えて記録だけする）。

    python tests/system/launch.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from tests.system.harness import Env  # noqa: E402

env = Env("launch", settings={"view_level": 4})
app, root, pump, check, section = env.app, env.root, env.pump, env.check, env.section
WP, stubs, saved = env.WP, env.stubs, env.saved
launched, dialogs, reg_writes = stubs.launched, stubs.dialogs, stubs.reg_writes

section("起動")
app._set_mode("vr")
app._set_profile(3)
check("起動モード・プロファイルを保存", saved()["mode"] == "vr" and saved()["profile"] == 3)
launched.clear()
app.launch_world(WP[0])
check("起動：引数", launched and launched[-1][0] == env.fake_exe and "--profile=3" in launched[-1]
      and "--no-vr" not in launched[-1])
check("起動：最終起動日時を記録・保存", env.saved_world(WP[0]).get("last_launched", 0) > 0)
check("起動：お知らせ", "Alpha.vrcw" in app.status.cget("text"))
app._set_mode("desktop")
app.settings.launch_args = '--fps=60 "--log x"'
app.launch_world(WP[1])
check("起動：デスクトップは --no-vr・追加の引数", "--no-vr" in launched[-1] and "--fps=60" in launched[-1]
      and "--log x" in launched[-1])
app.settings.launch_args = ""
app.apply_sort("launched")
pump(300)
check("最終起動順：最後に起動したワールドが先頭", env.tree_names()[0] == "Bravo", env.tree_names())
app.apply_sort("name")

section("解像度")
reg_writes.clear()
app.settings.resolution["desktop"].update(enabled=True, width=1280, height=720)
app.launch_world(WP[1])
check("解像度：有効なら起動の前に書き込み、お知らせに解像度", reg_writes and reg_writes[-1]["width"] == 1280
      and "1280x720" in app.status.cget("text"))
stubs.vrc_running[0] = True
reg_writes.clear()
app.launch_world(WP[1])
check("解像度：VRChat 起動中は書き込まず注意を出す", not reg_writes
      and app.t("res_skipped_running") in app.status.cget("text"))
stubs.vrc_running[0] = False
stubs.reg_result = (False, "denied")
n = len(launched)
app.launch_world(WP[1])
check("解像度：書き込み失敗でも起動し、注意を出す", "denied" in app.status.cget("text") and len(launched) == n + 1)
stubs.reg_result = (True, "")
app.settings.resolution["desktop"]["enabled"] = False
reg_writes.clear()
app.launch_world(WP[1])
check("解像度：無効なら書き込まない", not reg_writes)

section("起動できないとき")
app.settings.game_exe = os.path.join(env.work, "missing.exe")
n = len(launched)
app.launch_world(WP[1])
check("VRChat.exe が無ければエラー表示・起動しない", dialogs and dialogs[-1][0] == "error" and len(launched) == n)
dialogs.clear()
app.settings.game_exe = '"' + env.fake_exe + '"'
app.launch_world(WP[1])
check("VRChat.exe の前後の \" は無視", len(launched) == n + 1)
app.launcher.start = lambda a: (_ for _ in ()).throw(OSError("boom"))
app.launch_world(WP[1])
check("起動に失敗したらエラー表示", dialogs and dialogs[-1][0] == "error" and "boom" in dialogs[-1][2])
dialogs.clear()
del app.launcher.start
app.settings.game_exe = env.fake_exe
app._set_mode("vr")
env.finish()
