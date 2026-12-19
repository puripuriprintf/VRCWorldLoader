"""README 用の参考画像（スクリーンショット）を docs/images に作る。

    python tools/make_screenshots.py

架空のワールドと一時フォルダーの設定で起動して撮るので、自分の設定やワールドは写らない。
一時フォルダーは subst で空いているドライブ（X: など）に割り当てるので、ユーザー名も写らない。
画面をそのまま撮るため、撮影中はウィンドウの上に何も重ねないこと。
出すモニターは環境変数 VRCWL_TEST_MONITOR（Windows の表示番号）で選べる（既定はメイン）。
"""

import ctypes
import json
import math
import os
import random
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "docs", "images")
# 画像の組: 名前 → (保存先, 言語)。言語が None なら SHOTS の言語のまま撮る
SETS = {
    "ja": (OUT, None),                        # README.md 用
    "en": (os.path.join(OUT, "en"), "en"),    # README の English の部分で使う（すべて英語表示）
}
sys.path.insert(0, ROOT)

# 名前, サブフォルダー, 大きさ(MB), 何日前に追加, 何日前に更新, お気に入り, 何日前に起動（None は未起動）
WORLDS = [
    ("Sunset Rooftop Cafe", "", 84, 40.3, 3.1, True, 0.2),
    ("Starlight Observatory", "", 142, 75.6, 12.4, True, 2.3),
    ("Cozy Rainy Room", "Chill", 36, 31.2, 30.5, False, 5.6),
    ("Neon Arcade Street", "", 188, 9.8, 7.2, False, 1.4),
    ("Forest Shrine", "Japan", 97, 120.4, 45.7, False, None),
    ("Glass House by the Sea", "Chill", 121, 22.1, 20.3, False, 9.1),
    ("Snowy Cabin", "Chill", 52, 61.5, 60.2, False, None),
    ("Library of Lanterns", "", 73, 16.7, 15.6, False, 14.8),
    ("Sky Garden", "", 109, 2.9, 2.4, False, None),
    ("Midnight Train", "", 66, 88.2, 25.9, False, 30.2),
    ("Pixel Beach", "Game", 29, 140.6, 90.1, False, None),
    ("Crystal Cave", "Japan", 133, 41.4, 40.8, False, None),
]

# (ファイル名, テーマ, 言語, 表示, 追加の操作)
SHOTS = [
    ("01_light_large", "material_light", "ja", 0, None),
    ("02_dark_purple_medium", "dark_purple", "ja", 1, None),
    ("03_dark_ocean_small", "dark_ocean", "ja", 2, None),
    ("04_light_warm_list", "light_warm", "ja", 3, None),
    ("05_dark_details", "material_dark", "ja", 4, None),
    ("06_settings_general", "material_light", "ja", 1, "settings:general"),
    ("07_settings_appearance", "dark_forest", "ja", 1, "settings:appearance"),
    ("08_english_sort", "light_mint", "en", 1, "sort"),
]


PALETTES = [
    ("#ff9a5a", "#ffd27a", "#5b3a6e", "#2e2147"),
    ("#0b1a3a", "#2b3f7a", "#1a2244", "#0d1226"),
    ("#6c7a8c", "#a8b4c2", "#3e4a5a", "#262f3b"),
    ("#2a0f4a", "#e0407a", "#1b0d33", "#0d0620"),
    ("#9bd18b", "#e8f3c8", "#3f7a4a", "#234a2c"),
    ("#4fb3d9", "#c9f0ff", "#2b6f8f", "#174257"),
    ("#b9cfe6", "#f2f6fb", "#7f97b3", "#55697f"),
    ("#3a2a1a", "#f0b45a", "#5a3a22", "#2a1a10"),
    ("#7fd0c8", "#fff3d6", "#4f9a6a", "#2f6a44"),
    ("#141a33", "#5a4a9a", "#0f1426", "#070a14"),
    ("#ffb3c8", "#fff0c2", "#f08a5a", "#c25a3a"),
    ("#1a3a4a", "#5ad0e0", "#102a36", "#08161d"),
]


def make_thumbnail(path, index):
    """空・太陽・山並みの、それっぽいサムネイル画像を作る。"""
    from PIL import Image, ImageDraw, ImageFilter

    w, h = 640, 360
    top, bottom, hill1, hill2 = PALETTES[index % len(PALETTES)]
    rnd = random.Random(index * 7 + 3)

    def rgb(c):
        return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))

    img = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(img)
    t0, t1 = rgb(top), rgb(bottom)
    for y in range(h):
        k = y / (h - 1)
        d.line([(0, y), (w, y)], fill=tuple(int(a + (b - a) * k) for a, b in zip(t0, t1)))
    dark_sky = sum(t0) < 250
    if dark_sky:  # 夜空には星
        for _ in range(90):
            x, y = rnd.randrange(w), rnd.randrange(int(h * 0.6))
            r = rnd.choice((1, 1, 1, 2))
            d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 240))
    sx, sy, sr = rnd.randrange(120, w - 120), rnd.randrange(60, 150), rnd.randrange(26, 44)
    glow = Image.new("L", (w, h), 0)  # 太陽（月）のまわりのぼんやりした光
    ImageDraw.Draw(glow).ellipse((sx - sr * 3, sy - sr * 3, sx + sr * 3, sy + sr * 3), fill=110)
    glow = glow.filter(ImageFilter.GaussianBlur(sr * 1.5))
    img.paste((255, 245, 215) if not dark_sky else (220, 225, 255), mask=glow)
    d = ImageDraw.Draw(img)
    d.ellipse((sx - sr, sy - sr, sx + sr, sy + sr),
              fill=(255, 248, 220) if not dark_sky else (240, 240, 255))
    for color, base, amp in ((hill1, 0.62, 50), (hill2, 0.78, 36)):
        phase, freq = rnd.random() * 6, rnd.uniform(1.5, 3.2)
        pts = [(0, h)]
        for x in range(0, w + 1, 8):
            y = h * base - amp * math.sin(x / w * math.pi * freq + phase) \
                - amp * 0.4 * math.sin(x / w * math.pi * freq * 2.7 + phase)
            pts.append((x, y))
        pts.append((w, h))
        d.polygon(pts, fill=color)
    img.save(path, "PNG")


def set_creation_time(path, timestamp):
    """ファイルの作成日時（アプリの「追加日」）を変える。"""
    kernel32 = ctypes.windll.kernel32
    kernel32.CreateFileW.restype = ctypes.c_void_p
    handle = kernel32.CreateFileW(path, 0x100, 0x7, None, 3, 0x80, None)  # FILE_WRITE_ATTRIBUTES
    if handle in (None, ctypes.c_void_p(-1).value):
        return
    ft = int(timestamp * 10_000_000) + 116444736000000000
    created = ctypes.c_ulonglong(ft)
    kernel32.SetFileTime(ctypes.c_void_p(handle), ctypes.byref(created), None, None)
    kernel32.CloseHandle(ctypes.c_void_p(handle))


def free_drive_letter():
    used = ctypes.windll.kernel32.GetLogicalDrives()
    for letter in "XWVUTSRQPONMLKJ":
        if not used & (1 << (ord(letter) - ord("A"))):
            return letter + ":"
    raise RuntimeError("空いているドライブ文字がありません")


def prepare(drive):
    worlds_dir = os.path.join(drive + "\\", "VRChat", "Worlds")
    exe = os.path.join(drive + "\\", "SteamLibrary", "steamapps", "common", "VRChat", "VRChat.exe")
    os.makedirs(worlds_dir)
    os.makedirs(os.path.dirname(exe))
    open(exe, "wb").close()
    now = time.time()
    favorites, launched = [], {}
    from vrcwl.utils import fav_key
    for i, (name, sub, mb, added, modified, fav, last) in enumerate(WORLDS):
        folder = os.path.join(worlds_dir, sub)
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, name + ".vrcw")
        with open(path, "wb") as f:
            f.truncate(mb * 1024 * 1024 + i * 37_000)  # 中身は空（大きさだけ）
        set_creation_time(path, now - added * 86400)
        mtime = now - modified * 86400
        os.utime(path, (mtime, mtime))
        make_thumbnail(os.path.join(folder, name + ".png"), i)
        if fav:
            favorites.append(fav_key(path))
        if last is not None:
            launched[fav_key(path)] = now - last * 86400
    return worlds_dir, exe, favorites, launched


def shoot(tmp, set_name, name, theme, lang, view, action):
    """1枚撮る（別プロセスから呼ばれる）。"""
    out_dir, set_lang = SETS[set_name]
    lang = set_lang or lang
    import tkinter as tk
    from PIL import ImageGrab
    from vrcwl import thumbnails
    from vrcwl.app import VRChatWorldLoader
    from vrcwl.constants import SETTINGS_FORMAT
    from vrcwl.paths import DataPaths
    from tests.monitor import place

    with open(os.path.join(tmp, "worlds.json"), encoding="utf-8") as f:
        info = json.load(f)
    data_dir = os.path.join(tmp, f"data-{set_name}-{name}")
    os.makedirs(data_dir)
    with open(os.path.join(data_dir, "VRCWorldLoader_settings.json"), "w", encoding="utf-8") as f:
        # お気に入り・最終起動日時は、ワールドごとの記録（設定の形式 2）にして渡す
        worlds = {}
        for key in set(info["favorites"]) | set(info["launched"]):
            rec = {"path": key}
            if key in info["favorites"]:
                rec["favorite"] = True
            if key in info["launched"]:
                rec["last_launched"] = info["launched"][key]
            worlds[f"w{len(worlds)}"] = rec
        json.dump({"format": SETTINGS_FORMAT, "search_dirs": [info["worlds_dir"]],
                   "game_exe": info["exe"], "language": lang, "theme": theme,
                   "view_level": view, "window_size": "1280x800", "sort_key": "name",
                   "worlds": worlds}, f)

    thumbnails.ThumbnailLookup.start = lambda self, *a, **k: None  # ネットには出ない
    root = tk.Tk()
    app = VRChatWorldLoader(root, paths=DataPaths(data_dir), check_updates=False)
    place(root, 1280, 800)  # 出すモニターは VRCWL_TEST_MONITOR で選べる
    root.attributes("-topmost", True)

    def act():
        if action and action.startswith("settings:"):
            app.settings_panel.open()
            tab = action.split(":", 1)[1]
            root.after(700, lambda: app.settings_panel._set_tab(tab))
        elif action == "sort":
            app._choose_sort()
        root.after(1500, grab)

    def grab():
        root.update()
        x, y = root.winfo_rootx(), root.winfo_rooty()
        w, h = root.winfo_width(), root.winfo_height()
        ImageGrab.grab((x, y, x + w, y + h), all_screens=True).save(
            os.path.join(out_dir, name + ".png"), optimize=True)
        root.destroy()

    root.after(2500, act)
    root.mainloop()


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--shot":
        tmp, set_name, name = sys.argv[2], sys.argv[3], sys.argv[4]
        for shot in SHOTS:
            if shot[0] == name:
                shoot(tmp, set_name, *shot)
        return

    for out_dir, _lang in SETS.values():
        os.makedirs(out_dir, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="vrcwl_shots_")
    drive = free_drive_letter()
    subprocess.check_call(["subst", drive, tmp])
    try:
        worlds_dir, exe, favorites, launched = prepare(drive)
        with open(os.path.join(tmp, "worlds.json"), "w", encoding="utf-8") as f:
            json.dump({"worlds_dir": worlds_dir, "exe": exe, "favorites": favorites,
                       "launched": launched}, f)
        for set_name in SETS:
            for shot in SHOTS:
                print(f"撮影: {set_name}/{shot[0]}")
                subprocess.check_call([sys.executable, os.path.abspath(__file__),
                                       "--shot", tmp, set_name, shot[0]])
    finally:
        subprocess.call(["subst", drive, "/d"])
        shutil.rmtree(tmp, ignore_errors=True)
    print("保存先:", ", ".join(out_dir for out_dir, _lang in SETS.values()))


if __name__ == "__main__":
    main()
