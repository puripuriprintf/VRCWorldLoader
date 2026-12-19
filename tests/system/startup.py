"""起動・終了と再起動（1.1.0 までの設定からの乗り換え、フォルダーが無いとき、設定の引き継ぎ）。

    python tests/system/startup.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from tests.system.harness import Env, iter_widgets  # noqa: E402
from vrcwl.constants import SETTINGS_BACKUP_NAME  # noqa: E402
from vrcwl.utils import fav_key  # noqa: E402


def legacy(env):
    """1.1.0 までの形式（形式 1）の設定。初回の起動で形式 2 に乗り換える。"""
    return {"search_dir": env.worlds_dir, "language": "ja", "view_level": 0, "game_exe": env.fake_exe,
            "favorites": [fav_key(env.WP[1])], "memos": {fav_key(env.WP[2]): "前の版のメモ"}}


env = Env("startup", legacy_settings=legacy)
app, root, pump, check, section = env.app, env.root, env.pump, env.check, env.section
WP = env.WP

section("起動")
check("起動時に件数を表示", app.count_label.cget("text") == app.t("count", n=5), app.count_label.cget("text"))
check("起動時にサブフォルダーも含め5件", len(app.library.worlds) == 5)
check("起動時に画像の無いワールドを裏で探す", env.stubs.lookups and len(env.stubs.lookups[-1]) == 5)
check("起動時に設定を保存", os.path.isfile(env.dp.settings_path))
check("ウィンドウの大きさ", root.winfo_width() == 1200)
env.shot("start")

section("1.1.0 までの設定からの乗り換え")
saved = env.saved()
check("形式 2 で保存し直す", saved.get("format") == 2 and saved.get("search_dirs") == [env.worlds_dir]
      and "search_dir" not in saved and "favorites" not in saved, sorted(saved))
check("元の設定を控えとして残す", os.path.isfile(os.path.join(env.data_dir, SETTINGS_BACKUP_NAME)))
check("乗り換えたことをお知らせ", app.t("status_migrated", name=SETTINGS_BACKUP_NAME) in app.status_text,
      app.status_text)
check("お気に入り・メモを引き継ぐ", app.is_favorite(WP[1]) and app.get_memo(WP[2]) == "前の版のメモ")

section("フォルダーが無いとき")
app.settings.search_dirs = [os.path.join(env.work, "gone")]
app.library.scan(app.settings.search_dirs)
app._update_count()
app.render()
pump(300)
check("フォルダーが無いと件数の代わりにお知らせ", app.count_label.cget("text") == app.t("folder_missing"))
check("フォルダーが無いとワールドなしの表示", any(
    w.winfo_class() == "Label" and w.cget("text") == app.t("no_worlds") for w in iter_widgets(app.gallery.frame)))
app._set_view_level(4)
pump(300)
check("詳細表示でもワールドなしは表示が出る（表でなく案内）", app.gallery.wrap.winfo_ismapped())
app.settings.search_dirs = [env.worlds_dir]
app.scan_worlds()
app._set_view_level(1)

section("終了と再起動")
app.toggle_favorite(WP[1])  # 乗り換えたお気に入りを外し、Echo だけにする
app.toggle_favorite(WP[4])
app.set_memo(WP[4], "再起動後も残る")
app.launch_world(WP[0])
root.geometry("1000x700")
pump(500)
app._on_close()
check("終了でウィンドウの大きさを保存", env.saved()["window_size"] == "1000x700", env.saved()["window_size"])
env.start(keep_size=True)
app, root = env.app, env.root
check("再起動：設定を引き継ぐ", (app.settings.view_level, app.settings.ui_size, app.settings.language,
                                 app.settings.search_dirs) == (1, "standard", "ja", [env.worlds_dir]))
check("再起動：もう乗り換えない", not app.settings.migrated)
check("再起動：お気に入り・メモ・最終起動日時を引き継ぐ", app.is_favorite(WP[4])
      and app.get_memo(WP[4]) == "再起動後も残る" and app.last_launched(WP[0]) > 0)
check("再起動：お気に入りが先頭のカード", env.card_name(env.cards()[0]) == "Echo")
check("再起動：ウィンドウの大きさ", root.winfo_width() == 1000, root.winfo_width())
env.finish()
