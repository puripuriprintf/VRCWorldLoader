"""ドラッグ＆ドロップ：落としたものの扱い・WM_DROPFILES・OLE のドロップ先の登録・ドラッグ中の表示。
エクスプローラーからの本当のドラッグはテストでは起こせないので、手で試す。
COM の呼び方で直接呼ぶテストは tests/integration/test_dragdrop.py。

    python tests/system/dragdrop.py
"""
import ctypes
import os
import sys
import urllib.parse
from ctypes import wintypes

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from tests.integration.test_dragdrop import DroppedFilesTest  # noqa: E402
from tests.system.harness import Env  # noqa: E402
from tests.tk_wait import wait_until  # noqa: E402

env = Env("dragdrop")
app, root, pump, check, section = env.app, env.root, env.pump, env.check, env.section
WP, launched, worlds_dir = env.WP, env.stubs.launched, env.worlds_dir
new_dir = os.path.join(env.work, "worlds2")
os.makedirs(new_dir)
for n in ("X1", "X2"):
    open(os.path.join(new_dir, n + ".vrcw"), "wb").close()

section("落としたものの扱い")
check("ドロップを受け取れるウィンドウ", app.drop_hwnd is not None)
launched.clear()
app.handle_drop([WP[1]])
pump(200)
check("ワールドファイルを 1 つドロップすると起動", launched and launched[-1][-1].endswith(
    urllib.parse.quote(WP[1].replace("\\", "/"), safe="/:")), launched[-1:])
check("ドロップしたワールドを選ぶ", app.selected == WP[1])
n = len(launched)
app.handle_drop([WP[0], WP[1]])
check("2 つ以上は起動しない", len(launched) == n and app.status_text == app.t("status_drop_one"))
note = os.path.join(env.work, "note.txt")
open(note, "w").close()
app.handle_drop([note])
check("ワールドでもフォルダーでもないものはお知らせだけ",
      len(launched) == n and app.status_text == app.t("status_drop_unsupported"))
app.handle_drop([new_dir])
pump(300)
check("フォルダーをドロップすると検索フォルダーに追加", app.settings.search_dirs == [worlds_dir, new_dir]
      and len(app.library.worlds) == 7)
app.remove_search_dir(new_dir)
pump(200)

section("Windows からのドロップ")
# 実際の WM_DROPFILES（エクスプローラーと同じ形）をウィンドウに送る
hdrop = DroppedFilesTest.make_hdrop(None, [new_dir])
user32 = ctypes.WinDLL("user32")
user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
check("OLE を使うときは WM_DROPFILES の印（WS_EX_ACCEPTFILES）を付けない",
      app.file_drop.ole and not user32.GetWindowLongPtrW(app.drop_hwnd, -20) & 0x10)
check("WM_DROPFILES を送れる", user32.PostMessageW(app.drop_hwnd, 0x0233, hdrop, 0))
wait_until(root, lambda: len(app.settings.search_dirs) == 2)
pump(300)
check("WM_DROPFILES でフォルダーを追加", app.settings.search_dirs == [worlds_dir, new_dir],
      app.settings.search_dirs)
app.remove_search_dir(new_dir)
pump(200)
# 登録すると Windows がウィンドウに OleDropTargetInterface というプロパティを付ける
check("OLE のドロップ先を登録できた（ドラッグ中の表示ができる）", app.file_drop.ole)
user32.GetPropW.argtypes = [wintypes.HWND, wintypes.LPCWSTR]
user32.GetPropW.restype = ctypes.c_void_p
check("ウィンドウに OLE のドロップ先が付いている", user32.GetPropW(app.drop_hwnd, "OleDropTargetInterface"))

section("ドラッグ中の表示")


def texts():
    return [app.drop_overlay.itemcget(i, "text") for i in app.drop_overlay.find_all()
            if app.drop_overlay.type(i) == "text"]


app.show_drop_hint([WP[0]])
pump(200)
check("ドラッグ中：ウィンドウ全体を覆う表示", app.drop_overlay.winfo_ismapped()
      and app.drop_overlay.winfo_width() == root.winfo_width())
check("ドラッグ中：ワールドなら起動すると書く", texts() == [app.t("drop_title"),
      app.t("drop_launch", name=os.path.basename(WP[0]))], texts())
env.shot("drop_world")
app.show_drop_hint([new_dir, worlds_dir])
pump(200)
check("ドラッグ中：フォルダーなら追加・登録済みと書く", texts() == [app.t("drop_title"),
      app.t("drop_add_folder", name="worlds2"), app.t("drop_folder_exists", name="worlds")], texts())
app.show_drop_hint([note])
pump(200)
check("ドラッグ中：落とせないものはそう書く", texts() == [app.t("drop_refused"),
      app.t("status_drop_unsupported")], texts())
env.shot("drop_refused")
app.show_drop_hint([WP[0], WP[1]])
check("ドラッグ中：ワールド 2 つは 1 つずつと書く", texts()[1:] == [app.t("status_drop_one")])
app.show_drop_hint(None)
pump(100)
check("ドラッグが出たら表示を消す", app.drop_overlay is None)
env.finish()
