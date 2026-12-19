"""サムネイル：画像の設定・リセットと、カードへの表示（16:9 の枠いっぱい、隣の画像）。
画像の切り取り方そのものは tests/integration/test_thumbnails.py。

    python tests/system/thumbnails.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from PIL import Image, ImageDraw  # noqa: E402

from tests.system.harness import Env, REv  # noqa: E402

env = Env("thumbnails")
app, root, pump, check, section = env.app, env.root, env.pump, env.check, env.section
WP, stubs = env.WP, env.stubs
Image.new("RGB", (640, 360), "orange").save(os.path.join(env.worlds_dir, "Delta.png"))
app.gallery.images.clear()
app.rescan()
pump(500)


def near(px, rgb, tol=60):
    return all(abs(a - b) <= tol for a, b in zip(px, rgb))


section("サムネイルの設定・リセット")
stubs.file_answer[0] = env.image("pick.png")
app.set_custom_thumbnail(WP[2])
pump(500)
check("画像を選ぶと設定され、お知らせ", app.thumbnails.has_custom(WP[2])
      and app.status.cget("text") == app.t("status_thumb_set", name="Charlie"))
mid = env.center_color(env.card_image("Charlie"))
check("カードに設定した画像が出る", mid[1] > 150 and mid[0] < 80, mid)
stubs.captured.clear()
app.show_context_menu(REv(), WP[2])
check("設定済みならリセットを押せる", [i for i in stubs.captured[-1] if not i.get("sep")][4].get("enabled", True))
app.popup.close()
app.reset_custom_thumbnail(WP[2])
pump(300)
check("リセットで消える", not app.thumbnails.has_custom(WP[2]))
stubs.file_answer[0] = ""
app.set_custom_thumbnail(WP[2])
check("選ぶ画面でキャンセルなら何もしない", not app.thumbnails.has_custom(WP[2]) and not stubs.dialogs)
bad_pic = os.path.join(env.work, "bad.png")
with open(bad_pic, "wb") as f:
    f.write(b"broken")
stubs.file_answer[0] = bad_pic
app.set_custom_thumbnail(WP[2])
check("読めない画像はエラー表示", stubs.dialogs and stubs.dialogs[-1][0] == "error"
      and not app.thumbnails.has_custom(WP[2]))
stubs.dialogs.clear()
mid = env.center_color(env.card_image("Delta"))
check("ワールドの隣の画像（Delta.png）がカードに出る", mid[0] > 200 and 100 < mid[1] < 200, mid)
env.shot("thumbs")

section("カードの枠（16:9 で枠いっぱい）")
p = os.path.join(env.work, "bands.png")
im = Image.new("RGB", (900, 900))
d = ImageDraw.Draw(im)
for i, c in enumerate(["red", "lime", "blue"]):  # 上から 赤・緑・青
    d.rectangle((0, i * 300, 900, (i + 1) * 300), fill=c)
im.save(p)
app.thumbnails.save_custom(WP[1], p)
app.gallery.images.clear()
app._set_view_level(1)
app._set_view_level(0)
pump(800)
img = env.card_image("Bravo")
iw, ih = img.winfo_width(), img.winfo_height()
check("カードのサムネイル枠は 16:9", abs(iw / ih - 16 / 9) < 0.03, (iw, ih))
g = env.grab(img).convert("RGB")
m = max(6, iw // 20)  # 角丸の影響を避け、内側の上下左右の端近くを見る
check("設定したサムネイルが枠いっぱい（上下左右に帯がない）",
      near(g.getpixel((iw // 2, m)), (255, 0, 0)) and near(g.getpixel((iw // 2, ih - m)), (0, 0, 255))
      and near(g.getpixel((m, ih // 2)), (0, 255, 0)) and near(g.getpixel((iw - m, ih // 2)), (0, 255, 0)),
      [g.getpixel(q) for q in ((iw // 2, m), (iw // 2, ih - m), (m, ih // 2), (iw - m, ih // 2))])
env.finish()
