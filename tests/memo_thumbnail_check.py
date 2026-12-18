"""メモの吹き出しと、設定したサムネイルの保存を細かくテストする（実アプリを一時フォルダーで起動）。

    python tests/memo_thumbnail_check.py

吹き出し：カードのどこに乗せても出る・カード内の移動で消えない・クリックで消える・13pt 太字・
いつもカード（表では行）のすぐ下に出る・画面の下に入りきらないときはカードの上に出る。
サムネイル：16:9 の枠いっぱいに拡大・縮小し、中央を残して切り取る。
自分の設定やキャッシュには触れず、VRC Search にも問い合わせない。
画面の位置や色を確かめるので、実行中はウィンドウの上に何も重ねず、マウスも動かさないこと。
"""
import os
import tempfile
import sys
import time
import tkinter as tk

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = tempfile.mkdtemp(prefix="vrcwl_memo_thumb_check_")
sys.path.insert(0, REPO)

from PIL import Image, ImageDraw, ImageGrab  # noqa: E402

from vrcwl.app import VRChatWorldLoader  # noqa: E402
from vrcwl.paths import DataPaths  # noqa: E402
from vrcwl.thumbnails import ThumbnailLookup, ThumbnailStore  # noqa: E402
from vrcwl.ui.graphics import iter_widgets  # noqa: E402
from vrcwl.ui.tooltip import Tooltip  # noqa: E402
from vrcwl.utils import fav_key  # noqa: E402
from tests.monitor import chosen_monitor, place  # noqa: E402

results = []


def check(name, ok, detail=""):
    results.append((name, bool(ok)))
    print(("PASS " if ok else "FAIL ") + name + (f"  [{detail}]" if detail else ""))


# ---- 準備：一時フォルダーにワールドと設定 ------------------------------------
data_dir = os.path.join(WORK, "data")
lib_dir = os.path.join(WORK, "worlds")
os.makedirs(data_dir)
os.makedirs(lib_dir)
names = ["Alpha", "Bravo", "Charlie", "Delta"]
worlds = []
for n in names:
    p = os.path.join(lib_dir, n + ".vrcw")
    with open(p, "wb") as f:
        f.write(b"x")
    worlds.append(p)
SHORT, LONG = "短いメモ", "一行目のとても長いメモ " * 12 + "\n二行目"

ThumbnailLookup.start = lambda self, *a, **k: None  # VRC Search へは問い合わせない

paths = DataPaths(data_dir)
import json  # noqa: E402
with open(paths.settings_path, "w", encoding="utf-8") as f:
    json.dump({"search_dir": lib_dir, "language": "ja", "view_level": 0,
               "memos": {fav_key(worlds[0]): SHORT, fav_key(worlds[1]): LONG}}, f)

root = tk.Tk()
app = VRChatWorldLoader(root, paths)
root.attributes("-topmost", True)
place(root, 1200, 800)
pointer = [0, 0]
root.winfo_pointerxy = lambda: tuple(pointer)  # マウスの位置はテストで決める


def pump(ms):
    end = time.time() + ms / 1000
    while time.time() < end:
        root.update()
        time.sleep(0.01)


def center(w):
    return w.winfo_rootx() + w.winfo_width() // 2, w.winfo_rooty() + w.winfo_height() // 2


def tip_label():
    win = app.tooltip._win
    if win is None or not win.winfo_exists():
        return None
    return win.winfo_children()[0]


def move_into(widget, prev=None):
    """prev から widget へマウスが移ったときのイベントを起こす。"""
    pointer[:] = center(widget)
    if prev is not None:
        prev.event_generate("<Leave>")
    widget.event_generate("<Enter>")


def cards():
    """ギャラリーのカード（RoundCard）を、表示順に返す。"""
    return [w for w in app.gallery.frame.winfo_children()]


def card_parts(card):
    return [w for w in iter_widgets(card)
            if w.winfo_class() in ("Label", "Canvas", "Frame") and w.winfo_ismapped()
            and w.winfo_width() > 4 and w.winfo_height() > 4]


pump(800)

# ---- 1. 吹き出しの文字 -----------------------------------------------------------
def test_gallery(level_name):
    app._set_view_level(["large", "medium", "small", "list"].index(level_name))
    pump(600)
    cs = cards()
    check(f"[{level_name}] カードが4枚", len(cs) == 4, len(cs))
    c_short, c_long, c_none = cs[0], cs[1], cs[2]  # 名前順：Alpha, Bravo, Charlie
    parts = card_parts(c_short)
    # 短いメモ：画像の上に乗せる → 全文
    move_into(parts[-1])
    pump(Tooltip.DELAY_MS + 200)
    lab = tip_label()
    check(f"[{level_name}] 短いメモでもカードに乗せると表示", lab is not None and lab.cget("text") == SHORT,
          lab.cget("text") if lab else None)
    first_win = app.tooltip._win
    # カードの中の別の部品へ移っても出したまま（作り直さない）
    other = parts[len(parts) // 2]
    move_into(other, prev=parts[-1])
    pump(300)
    check(f"[{level_name}] カード内の移動で消えない", app.tooltip._win is first_win and first_win is not None)
    # カードの外（メモのないカード）へ出る → 消える
    none_parts = card_parts(c_none)
    move_into(none_parts[-1], prev=other)
    pump(Tooltip.DELAY_MS + 200)
    check(f"[{level_name}] カードの外へ出ると消え、メモのないカードでは出ない", tip_label() is None)
    # 長いメモ（改行あり）
    long_parts = card_parts(c_long)
    move_into(long_parts[-1], prev=none_parts[-1])
    pump(Tooltip.DELAY_MS + 200)
    lab = tip_label()
    check(f"[{level_name}] 長いメモは改行も含め全文", lab is not None and lab.cget("text") == LONG.strip())
    # クリックで消える（★ボタンなど <ButtonPress-1> を持つ部品・右クリック・ふつうの部品）
    for kind, button in (("左", 1), ("右", 3)):
        for widget in long_parts:
            app.tooltip.hide()
            move_into(widget)
            pump(Tooltip.DELAY_MS + 150)
            shown = tip_label() is not None
            widget.event_generate(f"<ButtonPress-{button}>")
            pump(60)
            if button == 3:
                app.popup.close()
            ok = shown and tip_label() is None
            if not ok:
                break
        check(f"[{level_name}] カード内のどの部品でも{kind}クリックで消える", ok, f"{widget.winfo_class()} {widget}")
    app.tooltip.hide()
    pump(50)


for level in ("large", "medium", "small", "list"):
    test_gallery(level)

# 吹き出しの見た目（13pt 太字）とスクリーンショット
app._set_view_level(0)
pump(600)
parts = card_parts(cards()[1])
move_into(parts[-1])
pump(Tooltip.DELAY_MS + 300)
lab = tip_label()
f = lab.cget("font") if lab else ""
import tkinter.font as tkfont  # noqa: E402
actual = tkfont.Font(root=root, font=f).actual() if lab else {}
check("吹き出しは太字", actual.get("weight") == "bold", actual)
check("吹き出しは 13pt（UI倍率込み）",
      actual.get("size") == max(7, int(round(13 * app.ui.scale))), actual.get("size"))
win = app.tooltip._win
x0, y0 = min(root.winfo_rootx(), win.winfo_rootx()), min(root.winfo_rooty(), win.winfo_rooty())
x1 = max(root.winfo_rootx() + root.winfo_width(), win.winfo_rootx() + win.winfo_width())
y1 = max(root.winfo_rooty() + root.winfo_height(), win.winfo_rooty() + win.winfo_height())
ImageGrab.grab((x0, y0, x1, y1), all_screens=True).save(os.path.join(WORK, "shot_tooltip.png"))
parts[-1].event_generate("<ButtonPress-1>")
pump(100)

# ---- 2. 詳細表示（表）：行のどの列でも ------------------------------------------
app._set_view_level(4)
pump(600)
tree = app.table.tree


def tree_motion(iid, col):
    x, y, w, h = tree.bbox(iid, col)
    pointer[:] = (tree.winfo_rootx() + x + w // 2, tree.winfo_rooty() + y + h // 2)
    tree.event_generate("<Motion>", x=x + w // 2, y=y + h // 2)


for col in ("#2", "#3", "#4", "#7"):
    app.tooltip.hide()
    tree_motion("0", col)
    pump(Tooltip.DELAY_MS + 200)
    lab = tip_label()
    check(f"[表] メモのある行の列 {col} で表示", lab is not None and lab.cget("text") == SHORT)
tree_motion("1", "#2")
pump(Tooltip.DELAY_MS + 200)
lab = tip_label()
check("[表] 別の行へ移ると、その行のメモに出し直す", lab is not None and lab.cget("text") == LONG.strip())
tree_motion("2", "#2")
pump(Tooltip.DELAY_MS + 200)
check("[表] メモのない行では出ない", tip_label() is None)
for kind, button in (("左", 1), ("右", 3)):
    app.tooltip.hide()
    tree_motion("0", "#4")
    pump(Tooltip.DELAY_MS + 200)
    shown = tip_label() is not None
    x, y, w, h = tree.bbox("0", "#4")
    tree.event_generate(f"<ButtonPress-{button}>", x=x + 5, y=y + 5)
    pump(60)
    if button == 3:
        app.popup.close()
    check(f"[表] {kind}クリックで消える", shown and tip_label() is None)
hx = tree.bbox("0", "#2")[0] + 5
tree_motion("0", "#2")
pump(Tooltip.DELAY_MS + 200)
tree.event_generate("<Motion>", x=hx, y=3)  # 見出しの上
pump(Tooltip.DELAY_MS + 200)
check("[表] 見出しの上では出ない", tip_label() is None)


# ---- 2.5 表示位置：いつもカード／行のすぐ下（マウスの位置によらない） ------------------
def tip_pos():
    w = app.tooltip._win
    w.update_idletasks()
    return w.winfo_rootx(), w.winfo_rooty(), w.winfo_width(), w.winfo_height()


gap = app.ui.px(4)
for level in (0, 3):  # 大・一覧
    app._set_view_level(level)
    pump(600)
    card = cards()[1]
    seen = set()
    for part in card_parts(card):
        app.tooltip.hide()
        move_into(part)
        pump(Tooltip.DELAY_MS + 150)
        if app.tooltip._win is None:
            seen.add(None)
            continue
        x, y, _w, _h = tip_pos()
        seen.add((x, y))
    expected = (card.winfo_rootx(), card.winfo_rooty() + card.winfo_height() + gap)
    check(f"[位置 level={level}] どの部品に乗せても同じ場所＝カードのすぐ下・左端そろえ",
          seen == {expected}, (seen, expected))
    app.tooltip.hide()

# 画面の下端にかかるカードは、カードのすぐ上に出す
app._set_view_level(0)
place(root, 1200, 800, dy=chosen_monitor()[3] - 420)  # モニターの下端から 420 上
pump(800)
card = cards()[1]
parts = card_parts(card)
move_into(parts[-1])
pump(Tooltip.DELAY_MS + 150)
x, y, w, h = tip_pos()
check("[位置] 下に入りきらないときはカードのすぐ上", y + h == card.winfo_rooty() - gap and x == card.winfo_rootx(),
      (x, y, w, h, card.winfo_rooty()))
app.tooltip.hide()
place(root, 1200, 800)
pump(800)

app._set_view_level(4)
pump(600)
tree = app.table.tree
seen = set()
for col in ("#2", "#3", "#5", "#8"):
    app.tooltip.hide()
    x0, y0, cw, ch = tree.bbox("1", col)
    for dx in (3, cw - 3):
        app.tooltip.hide()
        tree.event_generate("<Motion>", x=x0 + dx, y=y0 + ch // 2)
        pump(Tooltip.DELAY_MS + 150)
        seen.add(tip_pos()[:2] if app.tooltip._win else None)
bx = tree.bbox("1")
expected = (tree.winfo_rootx() + bx[0], tree.winfo_rooty() + bx[1] + bx[3] + gap)
check("[位置 表] どの列・どこに乗せても同じ場所＝行のすぐ下・左端そろえ", seen == {expected}, (seen, expected))
app.tooltip.hide()
ImageGrab.grab((root.winfo_rootx(), root.winfo_rooty(), root.winfo_rootx() + root.winfo_width(),
                root.winfo_rooty() + root.winfo_height()), all_screens=True)
tree.event_generate("<Motion>", x=bx[0] + 30, y=bx[1] + 3)
pump(Tooltip.DELAY_MS + 200)
ImageGrab.grab((root.winfo_rootx(), root.winfo_rooty(), root.winfo_rootx() + 1200,
                root.winfo_rooty() + 400), all_screens=True).save(os.path.join(WORK, "shot_table_pos.png"))
app.tooltip.hide()
app._set_view_level(0)
pump(600)
move_into(card_parts(cards()[1])[0])
pump(Tooltip.DELAY_MS + 200)
ImageGrab.grab((root.winfo_rootx(), root.winfo_rooty(), root.winfo_rootx() + 1200,
                root.winfo_rooty() + 500), all_screens=True).save(os.path.join(WORK, "shot_card_pos.png"))
app.tooltip.hide()

# ---- 3. サムネイルの保存（16:9 で枠いっぱい・中央を切り取り） ----------------------
store = ThumbnailStore(os.path.join(WORK, "cache"))
src_dir = os.path.join(WORK, "src")
os.makedirs(src_dir)


def banded(size, vertical):
    """端から順に 赤・緑・青 の3本の帯（中央が緑）。"""
    im = Image.new("RGB", size)
    d = ImageDraw.Draw(im)
    w, h = size
    cols = ["red", "lime", "blue"]
    for i, c in enumerate(cols):
        if vertical:
            d.rectangle((i * w // 3, 0, (i + 1) * w // 3, h), fill=c)
        else:
            d.rectangle((0, i * h // 3, w, (i + 1) * h // 3), fill=c)
    return im


def save(name, im):
    p = os.path.join(src_dir, name)
    im.save(p)
    wp = os.path.join(src_dir, name + ".vrcw")
    store.save_custom(wp, p)
    return Image.open(store.custom_cache_path(wp)).convert("RGB")


def near(px, rgb, tol=40):
    return all(abs(a - b) <= tol for a, b in zip(px, rgb))


cases = [("small_square.png", (50, 50)), ("tall.png", (300, 1000)), ("wide.png", (3000, 400)),
         ("exact169.png", (1920, 1080)), ("tiny.png", (1, 1)), ("huge.jpg", (6000, 4000))]
for name, size in cases:
    out = save(name, Image.new("RGB", size, "red"))
    corners = [out.getpixel(p) for p in ((0, 0), (639, 0), (0, 359), (639, 359), (320, 180))]
    check(f"[サムネイル] {name} {size} → 640x360 で四隅まで画像（帯なし）",
          out.size == (640, 360) and all(near(c, (255, 0, 0)) for c in corners), corners)

# 横長：左右が切れて中央が残る（左右の帯は細くなり、中央の緑が真ん中）
out = save("wide_bands.png", banded((3000, 400), vertical=True))
# 3000x400 → 2700x360 に拡大し、中央の 640 を残す：中央の緑の帯（幅900）だけが残り、左右の赤・青は切れる
check("[サムネイル] 横長は左右を切り取り、中央を残す",
      all(near(out.getpixel((x, 180)), (0, 255, 0)) for x in (2, 320, 637)))
# 縦長：上下が切れて中央が残る
out = save("tall_bands.png", banded((300, 1000), vertical=False))
# 300x1000 → 640x2133 に拡大し、中央の 360 を残す：中央の緑の帯だけが残る
check("[サムネイル] 縦長は上下を切り取り、中央を残す",
      all(near(out.getpixel((320, y)), (0, 255, 0)) for y in (2, 180, 357)))
# 帯の幅を切り取り幅より細くし、中央からずれていないことを確かめる（左右対称に切る）
im = Image.new("RGB", (1600, 400), "white")
ImageDraw.Draw(im).rectangle((780, 0, 819, 400), fill="black")  # ちょうど中央の黒い縦線
out = save("center_line.png", im).convert("L").point(lambda v: 255 if v < 128 else 0)
bx = out.getbbox()
check("[サムネイル] 切り取りは中央が基準（中央の線が中央に残る）",
      bx is not None and abs((bx[0] + bx[2]) / 2 - 320) <= 2, bx)
# 縦横比が保たれる：正方形の中の円が、切り取った後も円（横幅＝縦幅）
im = Image.new("RGB", (400, 400), "white")
ImageDraw.Draw(im).ellipse((150, 150, 250, 250), fill="black")
out = save("circle.png", im).convert("L").point(lambda v: 255 if v < 128 else 0)
bx = out.getbbox()
w, h = bx[2] - bx[0], bx[3] - bx[1]
check("[サムネイル] 縦横比を保つ（円が楕円にならない）", abs(w - h) <= 2, (w, h))
# 透明な部分は暗い背景色
im = Image.new("RGBA", (1600, 900), (0, 0, 0, 0))
out = save("transparent.png", im)
check("[サムネイル] 透明な部分は暗い背景色", near(out.getpixel((320, 180)), (0x20, 0x23, 0x2A), 8),
      out.getpixel((320, 180)))

# ---- 4. 画面上：設定したサムネイルがカードに 16:9 で表示される --------------------
store_app = app.thumbnails
p = os.path.join(src_dir, "for_card.png")
banded((900, 900), vertical=False).save(p)
store_app.save_custom(worlds[2], p)
app.gallery.images.clear()
app._set_view_level(0)
pump(800)
c = cards()[2]
img_label = [w for w in iter_widgets(c) if w.winfo_class() == "Label" and w.cget("image")][0]
iw, ih = img_label.winfo_width(), img_label.winfo_height()
check("[画面] カードのサムネイル枠は 16:9", abs(iw / ih - 16 / 9) < 0.03, (iw, ih))
grab = ImageGrab.grab((img_label.winfo_rootx(), img_label.winfo_rooty(),
                       img_label.winfo_rootx() + iw, img_label.winfo_rooty() + ih), all_screens=True)
grab.save(os.path.join(WORK, "shot_card_thumb.png"))
# 角丸の影響を避け、内側の上下左右の端近くを見る（上=赤、中央=緑、下=青、左右も画像）
g = grab.convert("RGB")
m = max(6, iw // 20)
check("[画面] 設定したサムネイルが枠いっぱい（上下左右に帯がない）",
      near(g.getpixel((iw // 2, m)), (255, 0, 0), 60) and near(g.getpixel((iw // 2, ih - m)), (0, 0, 255), 60)
      and near(g.getpixel((m, ih // 2)), (0, 255, 0), 60) and near(g.getpixel((iw - m, ih // 2)), (0, 255, 0), 60),
      [g.getpixel(q) for q in ((iw // 2, m), (iw // 2, ih - m), (m, ih // 2), (iw - m, ih // 2))])
ImageGrab.grab((root.winfo_rootx(), root.winfo_rooty(), root.winfo_rootx() + root.winfo_width(),
                root.winfo_rooty() + root.winfo_height()), all_screens=True).save(
    os.path.join(WORK, "shot_window.png"))

root.destroy()
failed = [n for n, ok in results if not ok]
print(f"\n{len(results) - len(failed)}/{len(results)} passed")
print("作業フォルダー（画面の画像など）:", WORK)
sys.exit(1 if failed else 0)
