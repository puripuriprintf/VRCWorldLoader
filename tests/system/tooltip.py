"""メモの吹き出し：カードのどこに乗せても出る・カード内の移動で消えない・クリックで消える・
13pt（太字にしない）・いつもカード（表では行）のすぐ下に出る・画面の下に入りきらないときはカードの上に出る。

    python tests/system/tooltip.py
"""
import os
import sys
import tkinter.font as tkfont

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from PIL import ImageGrab  # noqa: E402

from tests.monitor import chosen_monitor, place  # noqa: E402
from tests.system.harness import Env, iter_widgets  # noqa: E402
from vrcwl.ui.tooltip import Tooltip  # noqa: E402

env = Env("tooltip", worlds=["Alpha", "Bravo", "Charlie", "Delta"])
app, root, pump, check, pointer = env.app, env.root, env.pump, env.check, env.pointer
WORK, worlds = env.work, env.WP
SHORT, LONG = "短いメモ", "一行目のとても長いメモ " * 12 + "\n二行目"
app.set_memo(worlds[0], SHORT)
app.set_memo(worlds[1], LONG)
pump(400)


def cards():
    """ギャラリーのカード（RoundCard）を、表示順に返す。"""
    return env.cards()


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


def card_parts(card):
    return [w for w in iter_widgets(card)
            if w.winfo_class() in ("Label", "Canvas", "Frame") and w.winfo_ismapped()
            and w.winfo_width() > 4 and w.winfo_height() > 4]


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

# 吹き出しの見た目（13pt・太字にしない）とスクリーンショット
app._set_view_level(0)
pump(600)
parts = card_parts(cards()[1])
move_into(parts[-1])
pump(Tooltip.DELAY_MS + 300)
lab = tip_label()
f = lab.cget("font") if lab else ""
actual = tkfont.Font(root=root, font=f).actual() if lab else {}
check("吹き出しは太字にしない", actual.get("weight") == "normal", actual)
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
env.finish()
