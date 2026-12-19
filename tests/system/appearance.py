"""外観：テーマ・言語・UI の大きさの切り替え（画面を作り直しても設定パネルは開いたまま）。

    python tests/system/appearance.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from tests.system.harness import Env  # noqa: E402
from vrcwl import strings  # noqa: E402
from vrcwl.themes import THEME_ORDER, THEMES  # noqa: E402

env = Env("appearance")
app, root, pump, check, section = env.app, env.root, env.pump, env.check, env.section
saved, panel = env.saved, app.settings_panel
panel.open()
pump(300)
panel._set_tab("appearance")
pump(300)
env.shot("appearance")

section("テーマ")
for theme in THEME_ORDER:
    app.set_theme(theme)
    pump(400)
    check(f"テーマ {theme}：保存・画面を作り直してもパネルは開いたまま",
          saved()["theme"] == theme and app.root.cget("bg") == THEMES[theme]["BG"] and panel.is_open)
env.shot("theme_last")
app.set_theme("material_light")
pump(300)

section("言語")
for lang in strings.LANG_ORDER:
    app.set_language(lang)
    pump(400)
    check(f"言語 {lang}：保存・表示が切り替わる", saved()["language"] == lang
          and app.count_label.cget("text") == app.t("count", n=5))
app.set_language("ja")
pump(300)

section("UI の大きさ")
for size in ("large", "xlarge", "standard"):
    app.set_ui_size(size)
    pump(500)
    check(f"UIの大きさ {size}：保存・倍率", saved()["ui_size"] == size and app.ui.scale ==
          {"standard": 1.0, "large": 1.3, "xlarge": 1.6}[size])
    for level in (0, 3, 4):
        app._set_view_level(level)
        pump(300)
    env.shot(f"size_{size}")
panel.close()
pump(300)
env.finish()
