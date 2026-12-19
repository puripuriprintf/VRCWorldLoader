"""更新のお知らせ：新しい版があれば画面の下に出し、クリックで設定を開く。設定の「一般」に、
「今すぐ確認」「更新して再起動」（できないときは「ダウンロードのページを開く」）のボタンを出す。
GitHub への問い合わせはしない（見つかったときの処理を直接呼ぶ）。応答の読み方は tests/unit/test_updates.py、
ダウンロードと差し替えは tests/integration/test_selfupdate.py。

    python tests/system/updates.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from tests.system.harness import Env, appmod  # noqa: E402
from vrcwl.updates import Release  # noqa: E402

env = Env("updates")
app, root, pump, check, section = env.app, env.root, env.pump, env.check, env.section
opened = env.stubs.opened_urls

section("更新のお知らせ")
check("新しい版が無いときはお知らせを出さない", not app.update_label.winfo_ismapped())
release = appmod.RELEASE_PAGE_PREFIX + "tag/v9.9.9"
app._on_update_found("9.9.9", release)
pump(200)
check("新しい版があれば画面の下にお知らせ", app.update_label.winfo_ismapped()
      and "9.9.9" in app.update_label.cget("text"))
env.shot("update")
app.update_label.event_generate("<Button-1>")
pump(400)
panel = app.settings_panel
check("クリックで設定の「一般」を開く", panel.is_open and panel.tab == "general")
check("Python から動かしているときは「ダウンロードのページを開く」", panel.update_button is not None
      and panel.update_button._text == app.t("update_open_page")
      and app.t("update_manual_hint") in panel.update_label.cget("text"))
panel.update_button._cmd()
check("ボタンでリリースのページを開く", opened == [release])
appmod.selfupdate.updatable_asset = lambda release, kind=None, exe=None: object()  # 更新できることにする
started = []
app.start_self_update = lambda: started.append(1)
panel.refresh_general()
pump(400)
check("更新できるときは「更新して再起動」と「今すぐ確認」", panel.update_button._text == app.t("update_install", version="9.9.9")
      and panel.check_button.winfo_ismapped())
check("新しい版があるときも、今のバージョンを出す",
      panel.version_label.cget("text") == app.t("update_current", version=appmod.APP_VERSION))
env.shot("update_button")
panel.close()
pump(200)
app.set_language("en")
pump(400)
check("言語を変えてもお知らせは残る（訳も変わる）", app.update_label.winfo_ismapped()
      and app.update_label.cget("text").endswith(app.t("update_available", version="9.9.9")))
app.set_language("ja")
pump(400)
app.update_info = Release("9.9.9", "https://example.com/evil", {})
app.open_update_page()
check("このアプリのリリース以外の URL は開かない", opened == [release])
app.update_info = None
app.update_phase = "latest"
panel.open()
pump(400)
check("新しい版が無ければ「今すぐ確認」だけと今のバージョン", panel.update_button is None
      and panel.check_button._text == app.t("update_check_now")
      and panel.version_label.cget("text") == app.t("update_current", version=appmod.APP_VERSION)
      and panel.update_label.cget("text") == app.t("update_latest"))
checks = []
appmod.check_in_background = lambda *a, **k: checks.append(1)
check("起動したときの自動の確認は、待ち時間に数えない", app.update_check_wait() == 0)
panel.check_button._cmd()
pump(200)
check("「今すぐ確認」を押しても、ボタンは出たまま・文字は確認中に", panel.check_button.winfo_ismapped()
      and panel.update_label.cget("text") == app.t("update_checking") and checks == [1])
panel.check_button._cmd()
check("確かめている間にもう一度押しても、二重には確かめない", checks == [1])
app.update_phase = "latest"  # 確かめ終わったことにする
panel.check_button._cmd()
check("2 度目に押すと待ち時間を知らせ、問い合わせない", checks == [1]
      and panel.update_label.cget("text").startswith(app.t("update_wait", seconds=60)[:4]))
app.last_update_check -= 61  # 待ち時間を過ぎたことにする
panel.check_button._cmd()
check("待ち時間を過ぎれば、また確かめる", checks == [1, 1])
panel.close()
pump(200)
app.update_info = None
app._show_update_notice()
pump(100)
check("お知らせを消せる", not app.update_label.winfo_ismapped())
env.finish()
