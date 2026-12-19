"""更新のお知らせ：新しい版があれば画面の下に出し、クリックでリリースのページを開く。
GitHub への問い合わせはしない（見つかったときの処理を直接呼ぶ）。応答の読み方は tests/unit/test_updates.py。

    python tests/system/updates.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from tests.system.harness import Env, appmod  # noqa: E402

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
pump(100)
check("クリックでリリースのページを開く", opened == [release])
app.set_language("en")
pump(400)
check("言語を変えてもお知らせは残る（訳も変わる）", app.update_label.winfo_ismapped()
      and app.update_label.cget("text").endswith(app.t("update_available", version="9.9.9")))
app.set_language("ja")
pump(400)
app.update_info = ("9.9.9", "https://example.com/evil")
app.open_update_page()
check("このアプリのリリース以外の URL は開かない", opened == [release])
app.update_info = None
app._show_update_notice()
pump(100)
check("お知らせを消せる", not app.update_label.winfo_ismapped())
env.finish()
