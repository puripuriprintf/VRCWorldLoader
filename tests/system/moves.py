"""ワールドの記録：ファイルを移したり名前を変えたりしても、お気に入り・メモ・設定したサムネイルが付いていく。
細かい場合分けは tests/integration/test_records.py。

    python tests/system/moves.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from tests.system.harness import Env  # noqa: E402
from vrcwl.utils import fav_key  # noqa: E402

env = Env("moves")
app, root, pump, check, section = env.app, env.root, env.pump, env.check, env.section
WP = env.WP

section("移動・名前の変更")
app.toggle_favorite(WP[3])
app.set_memo(WP[3], "動かしても残る")
moved_dir = os.path.join(env.worlds_dir, "moved")
os.makedirs(moved_dir)
moved = os.path.join(moved_dir, "Delta renamed.vrcw")
custom_old = app.thumbnails.custom_cache_path(WP[3])
app.thumbnails.save_custom(WP[3], env.image("pick.png"))
os.replace(WP[3], moved)
app.rescan()
pump(400)
check("名前の変更・移動でお気に入り・メモが付いていく", app.is_favorite(moved)
      and app.get_memo(moved) == "動かしても残る" and not app.is_favorite(WP[3]))
check("設定したサムネイルも付いていく", app.thumbnails.has_custom(moved) and not os.path.exists(custom_old))
check("移動の引き継ぎをお知らせ", app.status_text.startswith(app.t("status_moved", n=1)), app.status_text)
check("引き継いだ記録を保存", fav_key(env.saved_world(moved).get("path", "")) == fav_key(moved))
check("付いていったワールドが先頭（お気に入り）", env.card_name(env.cards()[0]) == "Delta renamed")
os.replace(moved, WP[3])
os.rmdir(moved_dir)
app.rescan()
pump(300)
check("元に戻しても付いていく", app.get_memo(WP[3]) == "動かしても残る" and app.thumbnails.has_custom(WP[3]))

section("再起動しても残る")
os.replace(WP[3], moved_dir + ".vrcw")
env.restart()
app = env.app
check("閉じている間に移しても、次の起動で付いていく", app.get_memo(moved_dir + ".vrcw") == "動かしても残る"
      and app.is_favorite(moved_dir + ".vrcw"))
env.finish()
