"""VRC World Loader の総合テスト（実アプリを一時フォルダーで起動して画面の操作も再現する）。

    python tests/full_check.py

- 自分の設定・キャッシュ（ドキュメント\\VRCWorldLoader）には触れない（一時フォルダーを使う）
- VRChat は起動しない（起動処理を差し替えて引数だけ確かめる）
- VRChat のレジストリには書かない（書き込み先をテスト用のキーに差し替え、最後に消す）
- ネットワークには出ない（urlopen を差し替える）
- ファイル選択・メッセージの画面は出さない（差し替える）
- 画面の色を撮って確かめる項目があるので、実行中はウィンドウの上に何も重ねず、マウスも動かさないこと
- すべて成功なら終了コード 0。撮った画面の画像は最後に表示する作業フォルダーに残る
"""
import io
import json
import os
import re
import tempfile
import sys
import time
import tkinter as tk
import tkinter.font  # noqa: F401  （tk.font を使う）
import traceback
import urllib.parse

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = tempfile.mkdtemp(prefix="vrcwl_full_check_")
sys.path.insert(0, REPO)

from PIL import Image, ImageDraw, ImageGrab  # noqa: E402

import vrcwl.app as appmod  # noqa: E402
import vrcwl.thumbnails as thumbmod  # noqa: E402
import vrcwl.vrchat as vrcmod  # noqa: E402
from vrcwl import strings  # noqa: E402
from vrcwl.constants import SORT_KEYS, VIEW_LEVELS  # noqa: E402
from vrcwl.i18n import Translator  # noqa: E402
from vrcwl.library import WorldLibrary  # noqa: E402
from vrcwl.paths import DataPaths  # noqa: E402
from vrcwl.settings import AppSettings, sanitize_res_config  # noqa: E402
from vrcwl.themes import THEME_ORDER, THEMES  # noqa: E402
from vrcwl.thumbnails import ThumbnailLookup, ThumbnailStore  # noqa: E402
from vrcwl.ui.graphics import iter_widgets  # noqa: E402
from vrcwl.ui.tooltip import Tooltip  # noqa: E402
from vrcwl.ui.widgets import RoundSegment, ToggleSwitch  # noqa: E402
from vrcwl.utils import ellipsize, fav_key, fmt_size, fmt_time, world_stem  # noqa: E402
from tests.monitor import move, place  # noqa: E402

results = []
section_name = [""]


def section(name):
    section_name[0] = name
    print(f"\n=== {name} ===")


def check(name, ok, detail=""):
    results.append((section_name[0], name, bool(ok)))
    print(("PASS " if ok else "FAIL ") + name + ("" if ok or detail == "" else f"  [{detail}]"))


def safely(name, fn):
    """例外で止めずに、失敗として記録する。"""
    try:
        fn()
    except Exception:
        check(name + "（例外）", False, traceback.format_exc(limit=3))


# =====================================================================================
# A. ロジック（画面なし）
# =====================================================================================
section("A1 共通処理 utils")
check("fmt_size 0 B", fmt_size(0) == "0 B")
check("fmt_size 1023 B", fmt_size(1023) == "1023 B")
check("fmt_size 1.0 KB", fmt_size(1024) == "1.0 KB")
check("fmt_size 1.5 MB", fmt_size(1.5 * 1024 ** 2) == "1.5 MB")
check("fmt_size TB 以上も GB で表示", fmt_size(5 * 1024 ** 4) == "5120.0 GB")
check("fmt_time 0 は空", fmt_time(0) == "")
check("fmt_time 書式", re.fullmatch(r"\d{4}/\d{2}/\d{2} \d{2}:\d{2}", fmt_time(time.time())) is not None)
check("fmt_time 範囲外でも落ちない", fmt_time(1e20) == "")
check("fav_key 大文字小文字・区切りを正規化", fav_key(r"C:\A\B.vrcw") == fav_key("c:/a/b.VRCW"))
check("ellipsize 短い文字はそのまま", ellipsize("abc", 5) == "abc")
check("ellipsize 長い文字は … で max_chars 文字に", ellipsize("abcdefgh", 5) == "abcd…")
check("world_stem", world_stem(r"C:\x\My World.vrcw") == "My World")

section("A2 多言語 strings / i18n")
en = strings.STRINGS["en"]
for lang in strings.STRINGS:
    table = strings.STRINGS[lang]
    missing = sorted(set(en) - set(table))
    extra = sorted(set(table) - set(en))
    check(f"[{lang}] 英語と同じキーがそろっている", not missing and not extra, (missing, extra))
    bad = [k for k in en if k in table
           and set(re.findall(r"\{(\w+)\}", en[k])) != set(re.findall(r"\{(\w+)\}", table[k]))]
    check(f"[{lang}] 差し込み {{…}} の名前が英語と同じ", not bad, bad)
    empty = [k for k, v in table.items() if not str(v).strip()]
    check(f"[{lang}] 空の訳がない", not empty, empty)
check("言語の並び・名前がそろう", set(strings.LANG_ORDER) == set(strings.STRINGS) == set(strings.LANG_NAMES))
check("訳の無いキーはキーそのもの", Translator("ja").t("__nokey__") == "__nokey__")
check("未対応の言語は英語", Translator("xx").t("memo_save") == en["memo_save"])
check("差し込み", Translator("ja").t("count", n=3).startswith("3"))
check("テーマ：全テーマが同じ色名を持つ",
      all(set(THEMES[t]) == set(THEMES[THEME_ORDER[0]]) for t in THEME_ORDER))
check("テーマ：並び順と定義が一致", set(THEME_ORDER) == set(THEMES))
check("テーマ：全テーマに表示名がある", all(("theme_" + t) in en for t in THEME_ORDER))

section("A3 設定 settings")
sdir = os.path.join(WORK, "settings")
os.makedirs(sdir)
sp = os.path.join(sdir, "s.json")
s = AppSettings(sp, sdir)
check("ファイルが無いときの初期値", (s.theme, s.ui_size, s.window_size, s.mode, s.profile, s.sort_key,
                                    s.sort_desc, s.view_level) ==
      ("material_light", "standard", "1200x800", "vr", 0, "name", False, 1))
check("初期の検索フォルダーはアプリの場所", s.search_dir == sdir)
bad = {"theme": "nope", "language": "xx", "ui_size": "huge", "window_size": "big",
       "search_dir": os.path.join(WORK, "nothing"), "game_exe": "", "launch_args": 5,
       "mode": "vr2", "profile": True, "sort_key": "color", "view_level": 9,
       "favorites": "x", "last_launched": {"a": "x", "b": 1}, "memos": {"a": "  ", "b": "ok", "c": 3},
       "resolution": {"vr": {"width": -5, "height": 99999, "monitor": True, "pos_x": "1",
                             "enabled": 1}}}
with open(sp, "w", encoding="utf-8") as f:
    json.dump(bad, f)
s = AppSettings(sp, sdir)
check("不正な値は初期値に", (s.theme, s.ui_size, s.window_size, s.mode, s.profile, s.sort_key,
                           s.view_level, s.launch_args, s.favorites) ==
      ("material_light", "standard", "1200x800", "vr", 0, "name", 1, "", set()))
check("存在しない検索フォルダーはアプリの場所", s.search_dir == sdir)
check("空の VRChat.exe は既定の場所", s.game_exe.lower().endswith("vrchat.exe"))
check("最終起動日時：数値だけ残す", s.last_launched == {"b": 1})
check("メモ：空白だけ・文字以外は捨てる", s.memos == {"b": "ok"})
check("解像度：範囲外・型違いは初期値", s.resolution["vr"] == dict(
    enabled=True, fullscreen=False, width=0, height=0, monitor=0, pos_x=None, pos_y=None))
check("解像度：無いモードは初期値", s.resolution["desktop"]["enabled"] is False)
with open(sp, "w", encoding="utf-8") as f:
    f.write("{broken json")
check("壊れたJSONでも起動できる", AppSettings(sp, sdir).theme == "material_light")
with open(sp, "w", encoding="utf-8") as f:
    f.write("[1, 2]")
check("JSONが辞書でなくても起動できる", AppSettings(sp, sdir).theme == "material_light")
s = AppSettings(sp, sdir)
s.theme, s.language, s.profile, s.view_level = "dark_ocean", "ko", 3, 4
s.favorites = {"x"}
s.memos = {"k": "改行\nあり メモ"}
s.resolution["desktop"].update(enabled=True, width=1920, height=1080, pos_x=-10)
check("保存に成功すると None", s.save() is None)
check("保存後に一時ファイルが残らない", not os.path.exists(sp + ".tmp"))
s2 = AppSettings(sp, sdir)
check("保存→読み込みで同じ", s2.to_dict() == s.to_dict())
with open(sp, encoding="utf-8") as f:
    check("日本語はそのまま（エスケープしない）で保存", "改行" in f.read())
s3 = AppSettings(os.path.join(WORK, "no_such_dir", "s.json"), sdir)
check("保存できない場所なら例外を返す（落ちない）", isinstance(s3.save(), OSError))
check("sanitize_res_config：辞書以外は初期値", sanitize_res_config(None)["width"] == 0)
check("sanitize_res_config：上限ちょうどは有効",
      sanitize_res_config({"width": 16384, "monitor": -1, "pos_x": -100000})
      == dict(enabled=False, fullscreen=False, width=16384, height=0, monitor=-1,
              pos_x=-100000, pos_y=None))

section("A4 保存場所 paths")
dp = DataPaths(os.path.join(WORK, "dp"))
check("data_dir 指定時の設定ファイル・キャッシュの場所",
      dp.settings_path == os.path.join(WORK, "dp", "VRCWorldLoader_settings.json")
      and dp.cache_dir == os.path.join(WORK, "dp", "thumbnail_cache") and not dp.fallback)
legacy = os.path.join(WORK, "legacy_app")
os.makedirs(os.path.join(legacy, "thumbnail_cache"))
with open(os.path.join(legacy, "VRCWorldLoader_settings.json"), "w") as f:
    f.write('{"theme": "dark_forest"}')
with open(os.path.join(legacy, "thumbnail_cache", "a.jpg"), "wb") as f:
    f.write(b"img")
os.makedirs(dp.data_dir, exist_ok=True)
dp.app_dir = legacy
dp.migrate_legacy_files()
check("旧バージョンの設定を引き継ぐ", os.path.isfile(dp.settings_path))
check("旧バージョンのキャッシュを移す", os.path.isfile(os.path.join(dp.cache_dir, "a.jpg"))
      and not os.path.exists(os.path.join(legacy, "thumbnail_cache", "a.jpg")))
with open(dp.settings_path, "w") as f:
    f.write('{"theme": "light_mint"}')
dp.migrate_legacy_files()
with open(dp.settings_path) as f:
    check("新しい場所に設定があれば上書きしない", "light_mint" in f.read())
real = DataPaths()
check("通常はドキュメント\\VRCWorldLoader", real.data_dir.lower().endswith("documents\\vrcworldloader")
      or real.fallback, real.data_dir)

section("A5 ワールド一覧 library")
lib_dir = os.path.join(WORK, "lib")
os.makedirs(os.path.join(lib_dir, "sub", "deep"))
spec = [("b_world.vrcw", 300, 100, 200), ("A_World.VRCW", 100, 300, 100),
        (os.path.join("sub", "c world.vrcw"), 200, 200, 300),
        (os.path.join("sub", "deep", "d.vrcw"), 50, 50, 50), ("note.txt", 1, 1, 1)]
for name, size, *_ in spec:
    with open(os.path.join(lib_dir, name), "wb") as f:
        f.write(b"x" * size)
lib = WorldLibrary()
check("存在するフォルダー", lib.scan(lib_dir) is True and not lib.folder_missing)
names = sorted(os.path.basename(p) for p in lib.worlds)
check("サブフォルダーも探し、拡張子の大文字も拾い、他の拡張子は拾わない",
      names == ["A_World.VRCW", "b_world.vrcw", "c world.vrcw", "d.vrcw"], names)
by = {os.path.basename(p): p for p in lib.worlds}
for name, _size, ct, mt in spec[:4]:
    p = by[os.path.basename(name)]
    os.utime(p, (mt, mt))
    lib.meta[p] = (ct, mt, lib.meta[p][2])  # 作成日時はテスト用に差し替え
order = lambda key, desc, fav=(), launched=None: [os.path.basename(p) for p in  # noqa: E731
                                                  lib.sorted(key, desc, set(fav), launched or {})]
check("名前順（大文字小文字を区別しない）", order("name", False) ==
      ["A_World.VRCW", "b_world.vrcw", "c world.vrcw", "d.vrcw"])
check("名前の逆順", order("name", True) == ["d.vrcw", "c world.vrcw", "b_world.vrcw", "A_World.VRCW"])
check("追加日（新しい順）", order("added", True)[0] == "A_World.VRCW")
check("サイズ（大きい順）", order("size", True) == ["b_world.vrcw", "c world.vrcw", "A_World.VRCW", "d.vrcw"])
check("最終起動（新しい順・未起動は後ろ）",
      order("launched", True, launched={fav_key(by["d.vrcw"]): 10, fav_key(by["b_world.vrcw"]): 5})[:2]
      == ["d.vrcw", "b_world.vrcw"])
check("お気に入りは常に上（その中も並び順どおり）",
      order("name", False, fav=[fav_key(by["d.vrcw"]), fav_key(by["c world.vrcw"])]) ==
      ["c world.vrcw", "d.vrcw", "A_World.VRCW", "b_world.vrcw"])
check("存在しないフォルダーは False・一覧は空",
      lib.scan(os.path.join(WORK, "none")) is False and lib.folder_missing and not lib.worlds)
check("メタ情報が無いときは 0", lib.get_meta("zzz") == (0, 0, 0))

section("A6 VRChat の起動・解像度 vrchat")
check("PlayerPrefs の値名（djb2 xor）", vrcmod.unity_pref_name("Screenmanager Resolution Width")
      == "Screenmanager Resolution Width_h182942802")
check("起動引数：空白区切り", vrcmod.parse_launch_args("--fps=90  -screen-width 800")
      == ["--fps=90", "-screen-width", "800"])
check("起動引数：\"…\" は空白を含めて1つ", vrcmod.parse_launch_args('--log "C:\\a b\\c.txt" x')
      == ["--log", "C:\\a b\\c.txt", "x"])
check("起動引数：--url / --profile は除外（大文字も）",
      vrcmod.parse_launch_args("--URL=x --profile=3 --Profile 2 --ok") == ["2", "--ok"])
check("起動引数：空・None", vrcmod.parse_launch_args("") == [] and vrcmod.parse_launch_args(None) == [])
args = vrcmod.VRChatLauncher.build_args(r"C:\VRChat\VRChat.exe", r"D:\ワールド\My World#1.vrcw",
                                        2, "desktop", "--fps=60 --profile=9")
check("起動：exe・プロファイル・--no-vr・追加引数の順", args[:4] ==
      [r"C:\VRChat\VRChat.exe", "--profile=2", "--no-vr", "--fps=60"], args)
m = re.fullmatch(r"--url=create\?roomId=(\d+)&hidden=true&name=BuildAndRun&url=(.+)", args[-1])
check("起動：--url の形", m is not None, args[-1])
if m:
    check("起動：roomId は10桁", len(m.group(1)) == 10)
    check("起動：ファイルURL（日本語・空白・# をエンコード）",
          m.group(2) == "file:///D:/" + urllib.parse.quote("ワールド/My World#1.vrcw", safe="/")
          and urllib.parse.unquote(m.group(2)) == "file:///D:/ワールド/My World#1.vrcw", m.group(2))
args = vrcmod.VRChatLauncher.build_args("x.exe", "w.vrcw", 0, "vr", "")
check("起動：VR モードは --no-vr なし", "--no-vr" not in args and len(args) == 3)

import winreg  # noqa: E402
TEST_KEY = r"Software\VRCWorldLoaderTest_DeleteMe"
real_key = vrcmod.VRC_REG_PATH
vrcmod.VRC_REG_PATH = TEST_KEY  # 本物の VRChat の設定には書かない


def read_reg():
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, TEST_KEY)
    except OSError:
        return {}
    values, i = {}, 0
    while True:
        try:
            n, v, _t = winreg.EnumValue(key, i)
        except OSError:
            break
        values[n] = v
        i += 1
    winreg.CloseKey(key)
    return values


def del_reg():
    try:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, TEST_KEY)
    except OSError:
        pass


try:
    del_reg()
    key = winreg.CreateKey(winreg.HKEY_CURRENT_USER, TEST_KEY)
    winreg.SetValueEx(key, "Screenmanager Resolution Width_h999", 0, winreg.REG_DWORD, 1)
    winreg.CloseKey(key)
    ok, err = vrcmod.apply_resolution_to_registry(dict(
        enabled=True, fullscreen=True, width=1280, height=720, monitor=2, pos_x=-5, pos_y=None))
    reg = read_reg()
    check("解像度：書き込み成功", ok and err == "", err)
    check("解像度：既にある値名（ハッシュ付き）をそのまま使う",
          reg.get("Screenmanager Resolution Width_h999") == 1280
          and vrcmod.unity_pref_name("Screenmanager Resolution Width") not in reg)
    check("解像度：高さ・ウィンドウ幅・ネイティブ解像度オフ",
          reg.get(vrcmod.unity_pref_name("Screenmanager Resolution Height")) == 720
          and reg.get(vrcmod.unity_pref_name("Screenmanager Resolution Window Width")) == 1280
          and reg.get(vrcmod.unity_pref_name("Screenmanager Resolution Use Native")) == 0)
    check("解像度：フルスクリーン=1", reg.get(vrcmod.unity_pref_name("Screenmanager Fullscreen mode")) == 1)
    check("解像度：モニター番号は 0 始まりで保存", reg.get(vrcmod.unity_pref_name("UnitySelectMonitor")) == 1)
    check("解像度：負の位置は 32bit の2の補数",
          reg.get(vrcmod.unity_pref_name("Screenmanager Window Position X")) == 0xFFFFFFFB)
    check("解像度：位置が空なら書かない",
          vrcmod.unity_pref_name("Screenmanager Window Position Y") not in reg)
    del_reg()
    ok, _ = vrcmod.apply_resolution_to_registry(dict(
        enabled=True, fullscreen=False, width=0, height=0, monitor=0, pos_x=None, pos_y=None))
    reg = read_reg()
    check("解像度：幅・高さが 0 なら解像度は書かず、ウィンドウ表示=3だけ",
          ok and reg == {vrcmod.unity_pref_name("Screenmanager Fullscreen mode"): 3}, reg)
finally:
    del_reg()
    vrcmod.VRC_REG_PATH = real_key
check("テスト用のレジストリキーを消した", read_reg() == {})
check("VRChat の起動確認は落ちずに真偽を返す", isinstance(vrcmod.is_vrchat_running(), bool))

section("A7 サムネイル thumbnails")
tdir = os.path.join(WORK, "thumbs")
os.makedirs(os.path.join(tdir, "thumbnails"))
store = ThumbnailStore(os.path.join(WORK, "tcache"))
w1 = os.path.join(tdir, "World One.vrcw")
w2 = os.path.join(tdir, "World Two.vrcw")
w3 = os.path.join(tdir, "wrld_12345678-aaaa-bbbb-cccc-1234567890ab.vrcw")
w4 = os.path.join(tdir, "Four.vrcw")
for p in (w1, w2, w3, w4):
    open(p, "wb").close()
Image.new("RGB", (32, 18), "red").save(os.path.join(tdir, "World One.png"))
Image.new("RGB", (32, 18), "red").save(os.path.join(tdir, "thumbnails", "World Two.webp"))
check("ワールドの隣の画像", store.find_local(w1) == os.path.join(tdir, "World One.png"))
check("thumbnails フォルダーの画像", store.find_local(w2) == os.path.join(tdir, "thumbnails", "World Two.webp"))
check("画像が無ければ None", store.find_local(w4) is None)
check("ID はファイル名から", store.world_id_from_path(w3) == "wrld_12345678-aaaa-bbbb-cccc-1234567890ab")
with open(os.path.join(tdir, "Four.json"), "w") as f:
    json.dump({"worldId": "wrld_abcdef12"}, f)
check("ID は同名の JSON から", store.world_id_from_path(w4) == "wrld_abcdef12")
check("ID が無ければ None", store.world_id_from_path(w1) is None)
check("キャッシュ名に使えない文字は _", os.path.basename(store.api_cache_path(w1)) == "World_One.vrcw.jpg")
check("探す対象：画像のあるワールドは除く", not store.needs_lookup(w1) and store.needs_lookup(w4))
src = os.path.join(tdir, "src.png")
Image.new("RGB", (100, 100), "blue").save(src)
store.save_custom(w1, src)
check("優先順位：設定した画像 > 隣の画像", store.resolve(w1) == store.custom_cache_path(w1) and store.has_custom(w1))
store.remove_custom(w1)
check("リセットで隣の画像に戻る", store.resolve(w1) == os.path.join(tdir, "World One.png") and not store.has_custom(w1))
try:
    store.remove_custom(w1)
    check("無い画像のリセットでも落ちない", not store.has_custom(w1))
except Exception as exc:
    check("無い画像のリセットでも落ちない", False, exc)
bad_img = os.path.join(tdir, "bad.png")
with open(bad_img, "wb") as f:
    f.write(b"not an image")
try:
    store.save_custom(w4, bad_img)
    check("読めない画像は例外（呼び出し側でエラー表示）", False)
except Exception:
    check("読めない画像は例外（呼び出し側でエラー表示）", not store.has_custom(w4))
for name, size in (("sq", (50, 50)), ("tall", (90, 300)), ("wide", (3000, 400)), ("one", (1, 1))):
    p = os.path.join(tdir, name + ".png")
    Image.new("RGB", size, "red").save(p)
    store.save_custom(w4, p)
    out = Image.open(store.custom_cache_path(w4)).convert("RGB")
    check(f"設定した画像 {size} → 640x360 の枠いっぱい", out.size == (640, 360) and all(
        out.getpixel(q)[0] > 200 for q in ((0, 0), (639, 359), (320, 180))))
store.remove_custom(w4)

# VRC Search（ネットワークは差し替え）
png = io.BytesIO()
Image.new("RGB", (64, 36), "green").save(png, "PNG")
PNG = png.getvalue()
calls = []


class FakeResp:
    def __init__(self, body, gz=False):
        import gzip
        self.body = gzip.compress(body) if gz else body
        self.gz = gz

    def read(self):
        return self.body

    def info(self):
        return {"Content-Encoding": "gzip"} if self.gz else {}

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


responses = {}


def fake_urlopen(req, timeout=None):
    url = req.full_url
    calls.append((url, dict(req.header_items())))
    for prefix, body in responses.items():
        if url.startswith(prefix):
            if isinstance(body, Exception):
                raise body
            return body() if callable(body) else body
    raise OSError("unexpected url " + url)


thumbmod.urllib.request.urlopen = fake_urlopen
API = thumbmod.VRC_SEARCH_API
responses = {API + "/worlds/wrld_12345678": FakeResp(json.dumps(
    {"world": {"thumbnail": "https://img.example/1.png"}}).encode(), gz=True),
    "https://img.example/1.png": FakeResp(PNG)}
got = store.fetch_from_api(w3)
check("ID で検索して画像を保存（gzip 応答）", got == store.api_cache_path(w3) and os.path.isfile(got))
check("API に User-Agent を付ける", all("User-agent" in h for _u, h in calls))
n = len(calls)
store.fetch_from_api(w3)
check("2回目はキャッシュを使い通信しない", len(calls) == n)
w5 = os.path.join(tdir, "Sunset_Cafe-Night.vrcw")
open(w5, "wb").close()
responses = {API + "/worlds/search": lambda: FakeResp(json.dumps({"items": [
    {"name": "Other", "thumbnail": "https://img.example/other.png"},
    {"name": "Sunset Cafe Night", "thumbnail": "https://img.example/exact.png"}]}).encode()),
    "https://img.example/exact.png": FakeResp(PNG)}
calls.clear()
got = store.fetch_from_api(w5)
q = urllib.parse.parse_qs(urllib.parse.urlparse(calls[0][0]).query)
check("名前で検索（_ と - は空白に）", q.get("q") == ["Sunset Cafe Night"], q)
check("名前が一致する候補を選ぶ", got and calls[-1][0] == "https://img.example/exact.png")
w6 = os.path.join(tdir, "Nothing.vrcw")
open(w6, "wb").close()
responses = {API + "/worlds/search": FakeResp(b'{"items": []}')}
check("見つからなければ None", store.fetch_from_api(w6) is None)
responses = {API + "/worlds/search": FakeResp(json.dumps({"items": [
    {"name": "Nothing", "thumbnail": "http://insecure/x.png"}]}).encode())}
check("https 以外の画像は取りにいかない", store.fetch_from_api(w6) is None)
responses = {API: OSError("network down")}
check("通信エラーでも落ちず None", store.fetch_from_api(w6) is None)
responses = {API + "/worlds/search": FakeResp(b"<html>")}
check("壊れた応答でも落ちず None", store.fetch_from_api(w6) is None)

# 裏で順番に探す（待ち時間は 0 にする）
thumbmod.API_MIN_INTERVAL = 0
lk_store = ThumbnailStore(os.path.join(WORK, "lkcache"))
fetched = []
lk_store.fetch_from_api = lambda p: (fetched.append(p), p.endswith("Four.vrcw"))[1]
queue = []
lookup = ThumbnailLookup(lk_store, queue.append)
events = {}
lookup.start([w1, w2, w4, w6], on_start=lambda n: events.setdefault("start", n),
             on_found=lambda: events.setdefault("found", 0) or events.__setitem__("found", events.get("found", 0) + 1),
             on_finish=lambda f: events.setdefault("finish", f))
check("探索中は二重に始めない", lookup.running)
deadline = time.time() + 5
while time.time() < deadline and not any(getattr(fn, "__name__", "") == "finish" for fn in queue):
    time.sleep(0.02)
for fn in list(queue):
    fn()
check("画像の無いワールドだけ探す", sorted(fetched) == sorted([w4, w6]) and events.get("start") == 2, fetched)
check("見つかった件数を知らせて終わる", events.get("finish") == 1 and not lookup.running, events)
lookup.start([w1], on_start=lambda n: events.__setitem__("start2", n), on_found=None, on_finish=None)
check("探す対象が無ければ始めない", "start2" not in events and not lookup.running)

# =====================================================================================
# B. 画面（実アプリを一時フォルダーで起動）
# =====================================================================================
section("B0 起動")
data_dir = os.path.join(WORK, "appdata")
worlds_dir = os.path.join(WORK, "worlds")
os.makedirs(os.path.join(worlds_dir, "sub"))
WN = ["Alpha", "Bravo", "Charlie", "Delta", os.path.join("sub", "Echo")]
WP = []
for i, n in enumerate(WN):
    p = os.path.join(worlds_dir, n + ".vrcw")
    with open(p, "wb") as f:
        f.write(b"x" * (100 * (i + 1)))
    WP.append(p)
Image.new("RGB", (640, 360), "orange").save(os.path.join(worlds_dir, "Delta.png"))
fake_exe = os.path.join(WORK, "VRChat.exe")
open(fake_exe, "wb").close()

# 画面を出す差し替え（記録するだけ）
dialogs = []
appmod.messagebox.showerror = lambda *a, **k: dialogs.append(("error",) + a)
appmod.messagebox.showinfo = lambda *a, **k: dialogs.append(("info",) + a)
file_answer = [""]
appmod.filedialog.askopenfilename = lambda **k: file_answer[0]
import vrcwl.ui.settings_panel as panelmod  # noqa: E402
panelmod.filedialog.askdirectory = lambda **k: file_answer[0]
panelmod.filedialog.askopenfilename = lambda **k: file_answer[0]
launched = []
appmod.VRChatLauncher.start = staticmethod(lambda a: launched.append(a))
reg_writes = []
appmod.apply_resolution_to_registry = lambda cfg: (reg_writes.append(dict(cfg)), (True, ""))[1]
vrc_running = [False]
appmod.is_vrchat_running = lambda: vrc_running[0]
lookups = []
ThumbnailLookup.start = lambda self, worlds, **k: lookups.append(list(worlds))

dp = DataPaths(data_dir)
os.makedirs(data_dir, exist_ok=True)
with open(dp.settings_path, "w", encoding="utf-8") as f:
    json.dump({"search_dir": worlds_dir, "language": "ja", "view_level": 0, "game_exe": fake_exe}, f)

tk_errors = []
root = tk.Tk()
root.report_callback_exception = lambda et, ev, tb: tk_errors.append(
    "".join(traceback.format_exception(et, ev, tb, limit=4)))
app = appmod.VRChatWorldLoader(root, dp)
place(root, 1200, 800)  # 出すモニターは VRCWL_TEST_MONITOR で選べる
root.attributes("-topmost", True)
pointer = [0, 0]
root.winfo_pointerxy = lambda: tuple(pointer)


def pump(ms=300):
    end = time.time() + ms / 1000
    while time.time() < end:
        root.update()
        time.sleep(0.01)


def saved():
    with open(dp.settings_path, encoding="utf-8") as f:
        return json.load(f)


def cards():
    return list(app.gallery.frame.winfo_children())


def card_name(card):
    for w in iter_widgets(card):
        if w.winfo_class() == "Label" and w.cget("font") and w.cget("text") and not w.cget("image"):
            return w.cget("text")
    return None


def tree_names():
    return [app.table.tree.item(i, "values")[1] for i in app.table.tree.get_children()]


def shot(name):
    root.update()
    ImageGrab.grab((root.winfo_rootx(), root.winfo_rooty(), root.winfo_rootx() + root.winfo_width(),
                    root.winfo_rooty() + root.winfo_height()), all_screens=True).save(
        os.path.join(WORK, name + ".png"))


pump(800)
check("起動時に件数を表示", app.count_label.cget("text") == app.t("count", n=5), app.count_label.cget("text"))
check("起動時にサブフォルダーも含め5件", len(app.library.worlds) == 5)
check("起動時に画像の無いワールドを裏で探す", lookups and len(lookups[-1]) == 5)
check("起動時に設定を保存", os.path.isfile(dp.settings_path))
check("ウィンドウの大きさ", root.winfo_width() == 1200)
shot("b0_start")

section("B1 表示の切り替え")
for level, key in enumerate(VIEW_LEVELS):
    def run(level=level, key=key):
        app._set_view_level(level)
        pump(500)
        if key == "details":
            check(f"[{key}] 表に5行", len(app.table.tree.get_children()) == 5)
            check(f"[{key}] 表が見えてギャラリーは隠れる",
                  app.table.wrap.winfo_ismapped() and not app.gallery.wrap.winfo_ismapped())
        else:
            check(f"[{key}] カード5枚", len(cards()) == 5)
            check(f"[{key}] ギャラリーが見えて表は隠れる",
                  app.gallery.wrap.winfo_ismapped() and not app.table.wrap.winfo_ismapped())
        check(f"[{key}] 表示の大きさを保存", saved()["view_level"] == level)
        shot(f"b1_{key}")
    safely(f"表示 {key}", run)
app._set_view_level(1)
pump(400)


class Ev:
    def __init__(self, widget, delta):
        self.x_root = widget.winfo_rootx() + 20
        self.y_root = widget.winfo_rooty() + 20
        self.delta = delta


r = app.on_ctrl_wheel(Ev(app.world_area, -120))
pump(300)
check("Ctrl+ホイール下で1段小さく（小）", app.settings.view_level == 2 and r == "break")
app.on_ctrl_wheel(Ev(app.world_area, 120))
app.on_ctrl_wheel(Ev(app.world_area, 120))
app.on_ctrl_wheel(Ev(app.world_area, 120))
pump(300)
check("Ctrl+ホイール上で大きく、大より上には行かない", app.settings.view_level == 0)
check("ワールド表示の外では Ctrl+ホイールは効かない", app.on_ctrl_wheel(Ev(app.toolbar, -120)) is None
      and app.settings.view_level == 0)
app._set_view_level(4)
pump(400)

section("B2 並び替え・お気に入り")
check("名前順（昇順）", tree_names() == ["Alpha", "Bravo", "Charlie", "Delta", "Echo"], tree_names())
app._toggle_sort_direction()
pump(300)
check("降順に切り替え", tree_names()[0] == "Echo" and saved()["sort_desc"] is True)
app._toggle_sort_direction()
app.apply_sort("size")
pump(300)
check("サイズ順に切り替えると大きい順から", tree_names()[0] == "Echo" and saved()["sort_key"] == "size"
      and saved()["sort_desc"] is True)
app.apply_sort("size", toggle_same=True)
pump(300)
check("同じ見出しをもう一度で逆順", tree_names()[0] == "Alpha")
app.apply_sort("name")
pump(300)
check("名前順に戻すと昇順", tree_names()[0] == "Alpha" and saved()["sort_desc"] is False)
captured = []
real_open = app.popup.open
app.popup.open = lambda items, **k: (captured.append(items), real_open(items, **k))
app._choose_sort()
pump(200)
check("並び替えの候補は5つ・選択中に印", len(captured[-1]) == 5 and
      [i["checked"] for i in captured[-1]] == [True, False, False, False, False])
app.popup.close()
tree = app.table.tree
iid = tree.get_children()[2]  # Charlie
x, y, w, h = tree.bbox(iid, "#1")
tree.event_generate("<Button-1>", x=x + w // 2, y=y + h // 2)
pump(300)
check("★の列のクリックでお気に入り→一番上へ", tree_names()[0] == "Charlie"
      and fav_key(WP[2]) in saved()["favorites"])
check("お気に入りは★表示", tree.item(tree.get_children()[0], "values")[0] == "★")
app.toggle_favorite(WP[2])
pump(300)
check("もう一度でお気に入り解除", tree_names()[2] == "Charlie" and not saved()["favorites"])
heading_cmds = {c: tree.heading(c, "command") for c in ("name", "size", "memo")}
check("並び替えできる列の見出しはクリックできる・メモ列はできない",
      heading_cmds["name"] and heading_cmds["size"] and not heading_cmds["memo"])
check("並び替え中の見出しに ▲", tree.heading("name", "text").endswith("▲"))

section("B3 右クリックメニュー")
captured.clear()


class REv:
    x_root, y_root = 300, 300


app.show_context_menu(REv(), WP[0])
pump(200)
items = [i for i in captured[-1] if not i.get("sep")]
labels = [i["label"] for i in items]
check("メニューの項目", labels == [app.t("ctx_launch"), app.t("ctx_fav_add"), app.t("ctx_memo_add"),
                                   app.t("ctx_thumb_set"), app.t("ctx_thumb_reset"),
                                   app.t("ctx_thumb_refetch"), app.t("ctx_reveal")], labels)
check("サムネイル未設定ならリセットは押せない", items[4].get("enabled") is False)
app.popup.close()
items[1]["command"]()
pump(200)
app.show_context_menu(REv(), WP[0])
pump(200)
check("お気に入りのワールドは「お気に入りから外す」", app.t("ctx_fav_remove") in
      [i["label"] for i in captured[-1]])
app.popup.close()
app.toggle_favorite(WP[0])
pump(300)  # 作り直しを済ませてから
# 表の右クリック
iid = tree.get_children()[1]
x, y, w, h = tree.bbox(iid, "#2")
captured.clear()
tree.event_generate("<Button-3>", x=x + 5, y=y + 5, rootx=300, rooty=300)
pump(200)
check("表の右クリックで、その行を選んでメニュー", captured and tree.selection() == (iid,))
app.popup.close()

section("B4 メモ")
from vrcwl.ui import memo_dialog  # noqa: E402
opened = []
RealDialog = memo_dialog.MemoDialog


class SpyDialog(RealDialog):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        opened.append(self)


appmod.MemoDialog = SpyDialog
app.edit_memo(WP[0])
pump(300)
dlg = opened[-1]
check("メモ画面が開く・ワールド名を表示", dlg.win.winfo_exists() and any(
    w.winfo_class() == "Label" and w.cget("text") == "Alpha" for w in iter_widgets(dlg.win)))
dlg.text.insert("end", "  一行目\n二行目  ")
dlg.text.focus_force()  # キーはフォーカスのある部品へ届くので、先に合わせる
pump(100)
dlg.text.event_generate("<Control-Return>")
pump(300)
check("Ctrl+Enter で保存（前後の空白は除く）", app.get_memo(WP[0]) == "一行目\n二行目"
      and not dlg.win.winfo_exists())
check("メモを個人ドキュメントの設定ファイルへ保存", saved()["memos"].get(fav_key(WP[0])) == "一行目\n二行目")
check("保存のお知らせ", app.status.cget("text") == app.t("status_memo_set", name="Alpha"))
check("表のメモ列は改行を空白にして1行", tree.item(tree.get_children()[0], "values")[2] == "一行目 二行目")
app.edit_memo(WP[0])
pump(300)
dlg = opened[-1]
check("開き直すと今のメモが入っている", dlg.text.get("1.0", "end-1c") == "一行目\n二行目")
dlg.text.insert("end", "追記")
dlg.win.focus_force()  # キーはフォーカスのある部品へ届くので、先に合わせる
pump(100)
dlg.win.event_generate("<Escape>")
pump(200)
check("Esc でキャンセル（変わらない）", app.get_memo(WP[0]) == "一行目\n二行目" and not dlg.win.winfo_exists())
app.edit_memo(WP[0])
pump(300)
dlg = opened[-1]
dlg.text.delete("1.0", "end")
dlg._save()
pump(300)
check("空で保存すると削除", app.get_memo(WP[0]) == "" and fav_key(WP[0]) not in saved()["memos"])
check("削除のお知らせ", app.status.cget("text") == app.t("status_memo_removed", name="Alpha"))
app.set_memo(WP[1], "短いメモ")
app.set_memo(WP[3], "x" * 300)
pump(300)
captured.clear()
app.show_context_menu(REv(), WP[1])
check("メモがあれば「メモを編集…」", app.t("ctx_memo_edit") in [i["label"] for i in captured[-1]])
app.popup.close()
appmod.MemoDialog = RealDialog

section("B5 メモの吹き出し")


def tip():
    win = app.tooltip._win
    return win.winfo_children()[0].cget("text") if win is not None and win.winfo_exists() else None


def center(w):
    return w.winfo_rootx() + w.winfo_width() // 2, w.winfo_rooty() + w.winfo_height() // 2


for level in (0, 1, 2, 3):
    app._set_view_level(level)
    pump(500)
    cs = {card_name(c): c for c in cards()}
    for name, expect in (("Bravo", "短いメモ"), ("Delta", "x" * 300), ("Charlie", None)):
        c = cs.get(name) or next((v for k, v in cs.items() if k and k.startswith(name)), None)
        parts = [w for w in iter_widgets(c) if w.winfo_ismapped() and w.winfo_width() > 4]
        app.tooltip.hide()
        pointer[:] = center(parts[-1])
        parts[-1].event_generate("<Enter>")
        pump(Tooltip.DELAY_MS + 150)
        got = tip()
        check(f"[{VIEW_LEVELS[level]}] {name} に乗せると {'全文' if expect else '出ない'}", got == expect,
              (got or "")[:30])
        if expect:
            ww = app.tooltip._win
            check(f"[{VIEW_LEVELS[level]}] {name} 吹き出しはカードのすぐ下",
                  ww.winfo_rootx() == c.winfo_rootx()
                  and ww.winfo_rooty() == c.winfo_rooty() + c.winfo_height() + app.ui.px(4))
        parts[-1].event_generate("<ButtonPress-1>")
        pump(50)
    app.tooltip.hide()
app._set_view_level(4)
pump(400)
for iid in tree.get_children():
    name = tree.item(iid, "values")[1]
    x, y, w, h = tree.bbox(iid, "#5")
    app.tooltip.hide()
    tree.event_generate("<Motion>", x=x + 5, y=y + 5)
    pump(Tooltip.DELAY_MS + 150)
    expect = {"Bravo": "短いメモ", "Delta": "x" * 300}.get(name)
    check(f"[表] {name} の行で {'全文' if expect else '出ない'}", tip() == expect)
app.tooltip.hide()
bravo = [i for i in tree.get_children() if tree.item(i, "values")[1] == "Bravo"][0]
x, y, w, h = tree.bbox(bravo, "#2")
tree.event_generate("<Motion>", x=x + 5, y=y + 5)
pump(Tooltip.DELAY_MS + 150)
font = tk.font.Font(root=root, font=app.tooltip._win.winfo_children()[0].cget("font")).actual()
check("吹き出しの文字は 13pt 太字", font["size"] == round(13 * app.ui.scale) and font["weight"] == "bold", font)
x0, y0, rw, rh = tree.bbox(bravo)
check("[表] 吹き出しは行のすぐ下・左端そろえ",
      app.tooltip._win.winfo_rootx() == tree.winfo_rootx() + x0
      and app.tooltip._win.winfo_rooty() == tree.winfo_rooty() + y0 + rh + app.ui.px(4))
app.tooltip.hide()

section("B6 サムネイルの設定・リセット")
app._set_view_level(0)
pump(400)
pic = os.path.join(WORK, "pick.png")
Image.new("RGB", (300, 300), (10, 200, 10)).save(pic)
file_answer[0] = pic
app.set_custom_thumbnail(WP[2])
pump(500)
check("画像を選ぶと設定され、お知らせ", app.thumbnails.has_custom(WP[2])
      and app.status.cget("text") == app.t("status_thumb_set", name="Charlie"))
c = [c for c in cards() if card_name(c) == "Charlie"][0]
img = [w for w in iter_widgets(c) if w.winfo_class() == "Label" and w.cget("image")][0]
g = ImageGrab.grab((img.winfo_rootx(), img.winfo_rooty(), img.winfo_rootx() + img.winfo_width(),
                    img.winfo_rooty() + img.winfo_height()), all_screens=True).convert("RGB")
mid = g.getpixel((g.width // 2, g.height // 2))
check("カードに設定した画像が出る", mid[1] > 150 and mid[0] < 80, mid)
captured.clear()
app.show_context_menu(REv(), WP[2])
check("設定済みならリセットを押せる", [i for i in captured[-1] if not i.get("sep")][4].get("enabled", True))
app.popup.close()
app.reset_custom_thumbnail(WP[2])
pump(300)
check("リセットで消える", not app.thumbnails.has_custom(WP[2]))
file_answer[0] = ""
app.set_custom_thumbnail(WP[2])
check("選ぶ画面でキャンセルなら何もしない", not app.thumbnails.has_custom(WP[2]) and not dialogs)
bad_pic = os.path.join(WORK, "bad.png")
with open(bad_pic, "wb") as f:
    f.write(b"broken")
file_answer[0] = bad_pic
app.set_custom_thumbnail(WP[2])
check("読めない画像はエラー表示", dialogs and dialogs[-1][0] == "error" and not app.thumbnails.has_custom(WP[2]))
dialogs.clear()
c = [c for c in cards() if card_name(c) == "Delta"][0]
img = [w for w in iter_widgets(c) if w.winfo_class() == "Label" and w.cget("image")][0]
g = ImageGrab.grab((img.winfo_rootx(), img.winfo_rooty(), img.winfo_rootx() + img.winfo_width(),
                    img.winfo_rooty() + img.winfo_height()), all_screens=True).convert("RGB")
mid = g.getpixel((g.width // 2, g.height // 2))
check("ワールドの隣の画像（Delta.png）がカードに出る", mid[0] > 200 and 100 < mid[1] < 200, mid)
shot("b6_thumbs")

section("B7 起動")
app._set_mode("vr")
app._set_profile(3)
check("起動モード・プロファイルを保存", saved()["mode"] == "vr" and saved()["profile"] == 3)
launched.clear()
app.launch_world(WP[0])
check("起動：引数", launched and launched[-1][0] == fake_exe and "--profile=3" in launched[-1]
      and "--no-vr" not in launched[-1])
check("起動：最終起動日時を記録・保存", fav_key(WP[0]) in saved()["last_launched"])
check("起動：お知らせ", "Alpha.vrcw" in app.status.cget("text"))
app._set_mode("desktop")
app.settings.launch_args = '--fps=60 "--log x"'
app.launch_world(WP[1])
check("起動：デスクトップは --no-vr・追加の引数", "--no-vr" in launched[-1] and "--fps=60" in launched[-1]
      and "--log x" in launched[-1])
app.settings.launch_args = ""
app.apply_sort("launched")
pump(300)
check("最終起動順：最後に起動したワールドが先頭", tree_names()[0] == "Bravo" if VIEW_LEVELS[app.settings.view_level] == "details"
      else app.library.sorted("launched", True, set(), app.settings.last_launched)[0] == WP[1])
app.apply_sort("name")
# 解像度
reg_writes.clear()
app.settings.resolution["desktop"].update(enabled=True, width=1280, height=720)
app.launch_world(WP[1])
check("解像度：有効なら起動の前に書き込み、お知らせに解像度", reg_writes and reg_writes[-1]["width"] == 1280
      and "1280x720" in app.status.cget("text"))
vrc_running[0] = True
reg_writes.clear()
app.launch_world(WP[1])
check("解像度：VRChat 起動中は書き込まず注意を出す", not reg_writes
      and app.t("res_skipped_running") in app.status.cget("text"))
vrc_running[0] = False
appmod.apply_resolution_to_registry = lambda cfg: (False, "denied")
app.launch_world(WP[1])
check("解像度：書き込み失敗でも起動し、注意を出す", "denied" in app.status.cget("text") and len(launched) >= 4)
appmod.apply_resolution_to_registry = lambda cfg: (reg_writes.append(dict(cfg)), (True, ""))[1]
app.settings.resolution["desktop"]["enabled"] = False
reg_writes.clear()
app.launch_world(WP[1])
check("解像度：無効なら書き込まない", not reg_writes)
app.settings.game_exe = os.path.join(WORK, "missing.exe")
n = len(launched)
app.launch_world(WP[1])
check("VRChat.exe が無ければエラー表示・起動しない", dialogs and dialogs[-1][0] == "error" and len(launched) == n)
dialogs.clear()
app.settings.game_exe = '"' + fake_exe + '"'
app.launch_world(WP[1])
check("VRChat.exe の前後の \" は無視", len(launched) == n + 1)
app.launcher.start = lambda a: (_ for _ in ()).throw(OSError("boom"))
app.launch_world(WP[1])
check("起動に失敗したらエラー表示", dialogs and dialogs[-1][0] == "error" and "boom" in dialogs[-1][2])
dialogs.clear()
del app.launcher.start
app.settings.game_exe = fake_exe
app._set_mode("vr")

section("B8 設定パネル")
panel = app.settings_panel
panel.open()
pump(500)
check("開く", panel.is_open and panel.win.winfo_ismapped())
shot("b8_general")


def entries():
    return [w for w in iter_widgets(panel.win) if w.winfo_class() == "Entry"]


ents = entries()
check("一般タブ：入力欄3つ（フォルダー・exe・引数）", len(ents) == 3, len(ents))
check("一般タブ：今の値が入っている", ents[0].get() == worlds_dir and ents[1].get() == fake_exe)
new_dir = os.path.join(WORK, "worlds2")
os.makedirs(new_dir)
for n in ("X1", "X2"):
    open(os.path.join(new_dir, n + ".vrcw"), "wb").close()
ents[0].delete(0, "end")
ents[0].insert(0, os.path.join(WORK, "no_such_folder"))
panel.run_commits()
pump(200)
check("存在しないフォルダーは確定しない", app.settings.search_dir == worlds_dir)
ents[0].delete(0, "end")
ents[0].insert(0, new_dir)
ents[0].focus_force()
pump(100)
ents[0].event_generate("<Return>")
pump(400)
check("フォルダーを変えると探し直す", app.settings.search_dir == new_dir and len(app.library.worlds) == 2
      and saved()["search_dir"] == new_dir)
file_answer[0] = worlds_dir
browse = [w for w in iter_widgets(panel.win) if w.__class__.__name__ == "RoundButton"
          and getattr(w, "_text", None) == app.t("browse")]
if browse:
    browse[0]._cmd()
    pump(400)
    check("「参照」でフォルダーを選ぶと探し直す", app.settings.search_dir == worlds_dir and len(app.library.worlds) == 5)
else:
    check("「参照」ボタンが見つかる", False)
    ents = entries()
    ents[0].delete(0, "end")
    ents[0].insert(0, worlds_dir)
    panel.run_commits()
    pump(400)
    check("フォルダーを元に戻す", app.settings.search_dir == worlds_dir)
ents = entries()
ents[1].delete(0, "end")
ents[1].insert(0, os.path.join(WORK, "nope.exe"))
panel.run_commits()
check("存在しない VRChat.exe は確定しない", app.settings.game_exe == fake_exe)
ents[2].delete(0, "end")
ents[2].insert(0, "  --fps=72  ")
panel.run_commits()
check("起動引数を保存（前後の空白は除く）", saved()["launch_args"] == "--fps=72")
ents[2].delete(0, "end")
panel.run_commits()
widths = {panel.win.winfo_width()}
for tab in ("resolution", "appearance", "general"):
    panel._set_tab(tab)
    pump(300)
    check(f"タブ {tab} に切り替え", panel.tab == tab and panel.is_open)
    widths.add(panel.win.winfo_width())
    if tab != "general":
        shot(f"b8_{tab}")
check("タブを切り替えてもパネルの幅は同じ", len(widths) == 1, widths)
panel._set_tab("resolution")
pump(300)
toggles = [w for w in iter_widgets(panel.win) if isinstance(w, ToggleSwitch)]
check("解像度タブ：スイッチ2つ", len(toggles) == 2)
mode_now = panel.res_mode_view
toggles[0]._toggle()
check("解像度：有効スイッチを保存", saved()["resolution"][mode_now]["enabled"] is True)
toggles[0]._toggle()
captured.clear()
preset_btn = [w for w in iter_widgets(panel.win) if w.__class__.__name__ == "RoundButton"
              and "▾" in str(getattr(w, "_text", ""))]
if preset_btn:
    preset_btn[0]._cmd()
    pump(200)
    item = [i for i in captured[-1] if "1080p" in i["label"]][0]
    app.popup.close()
    item["command"]()
    pump(200)
    check("解像度：プリセットで幅・高さを設定", saved()["resolution"][mode_now]["width"] == 1920
          and saved()["resolution"][mode_now]["height"] == 1080)
else:
    check("解像度：プリセットのボタンが見つかる", False)
ents = entries()
check("解像度：入力欄5つ（幅・高さ・モニター・X・Y）", len(ents) == 5, len(ents))
ents[0].delete(0, "end")
ents[0].insert(0, "abc")
panel.run_commits()
check("解像度：数字以外は確定しない", app.settings.resolution[mode_now]["width"] == 1920)
ents[0].delete(0, "end")
ents[0].insert(0, "99999")
panel.run_commits()
check("解像度：範囲外は確定しない", app.settings.resolution[mode_now]["width"] == 1920)
ents[3].delete(0, "end")
ents[3].insert(0, "-200")
panel.run_commits()
check("解像度：負の位置を保存", saved()["resolution"][mode_now]["pos_x"] == -200)
ents[3].delete(0, "end")
panel.run_commits()
check("解像度：空にすると位置の指定なし", saved()["resolution"][mode_now]["pos_x"] is None)
other = "desktop" if mode_now == "vr" else "vr"
panel._set_res_mode(other)
pump(300)
check("解像度：もう一方のモードは別の設定を表示", panel.res_mode_view == other
      and entries()[0].get() == str(app.settings.resolution[other]["width"])
      and app.settings.resolution[other]["width"] != app.settings.resolution[mode_now]["width"],
      (entries()[0].get(), app.settings.resolution[other]["width"]))
panel.close()
pump(500)
check("閉じる", not panel.is_open)
panel.open()
pump(400)
panel.win.event_generate("<ButtonPress-1>", x=-50, y=10, rootx=root.winfo_rootx() + 30,
                         rooty=root.winfo_rooty() + 300)
pump(400)
check("パネルの外をクリックで閉じる", not panel.is_open)
panel.open()
pump(400)
root.focus_force()  # Tk はキーをフォーカスのある部品へ送るので、先に合わせておく
pump(100)
root.event_generate("<Escape>")
pump(400)
check("Esc で閉じる", not panel.is_open)

section("B9 外観（テーマ・言語・UIの大きさ）")
panel.open()
pump(300)
panel._set_tab("appearance")
pump(300)
for theme in THEME_ORDER:
    app.set_theme(theme)
    pump(400)
    check(f"テーマ {theme}：保存・画面を作り直してもパネルは開いたまま",
          saved()["theme"] == theme and app.root.cget("bg") == THEMES[theme]["BG"] and panel.is_open)
shot("b9_theme_last")
app.set_theme("material_light")
pump(300)
for lang in strings.LANG_ORDER:
    app.set_language(lang)
    pump(400)
    check(f"言語 {lang}：保存・表示が切り替わる", saved()["language"] == lang
          and app.count_label.cget("text") == app.t("count", n=5))
app.set_language("ja")
pump(300)
for size in ("large", "xlarge", "standard"):
    app.set_ui_size(size)
    pump(500)
    check(f"UIの大きさ {size}：保存・倍率", saved()["ui_size"] == size and app.ui.scale ==
          {"standard": 1.0, "large": 1.3, "xlarge": 1.6}[size])
    for level in (0, 3, 4):
        app._set_view_level(level)
        pump(300)
    shot(f"b9_size_{size}")
panel.close()
pump(300)
app._set_view_level(0)
pump(300)

section("B10 フォルダーが無いとき・終了と再起動")
app.settings.search_dir = os.path.join(WORK, "gone")
app.library.scan(app.settings.search_dir)
app._update_count()
app.render()
pump(300)
check("フォルダーが無いと件数の代わりにお知らせ", app.count_label.cget("text") == app.t("folder_missing"))
check("フォルダーが無いとワールドなしの表示", any(
    w.winfo_class() == "Label" and w.cget("text") == app.t("no_worlds") for w in iter_widgets(app.gallery.frame)))
app._set_view_level(4)
pump(300)
check("詳細表示でもワールドなしは表示が出る（表でなく案内）", app.gallery.wrap.winfo_ismapped())
app.settings.search_dir = worlds_dir
app.scan_worlds()
app._set_view_level(1)
app.toggle_favorite(WP[4])
app.set_memo(WP[4], "再起動後も残る")
root.geometry("1000x700")
pump(500)
app._on_close()
check("終了でウィンドウの大きさを保存", saved()["window_size"] == "1000x700", saved()["window_size"])
check("Tk のコールバックで例外なし（1回目の起動）", not tk_errors, "\n".join(tk_errors)[:2000])

root = tk.Tk()
root.report_callback_exception = lambda et, ev, tb: tk_errors.append(
    "".join(traceback.format_exception(et, ev, tb, limit=4)))
app = appmod.VRChatWorldLoader(root, DataPaths(data_dir))
move(root)  # 大きさは保存したものを使い、位置だけそろえる
pump(800)
check("再起動：設定を引き継ぐ", (app.settings.view_level, app.settings.ui_size, app.settings.language,
                                 app.settings.search_dir) == (1, "standard", "ja", worlds_dir))
check("再起動：お気に入り・メモ・最終起動日時を引き継ぐ", app.is_favorite(WP[4])
      and app.get_memo(WP[4]) == "再起動後も残る" and fav_key(WP[0]) in app.settings.last_launched)
check("再起動：お気に入りが先頭のカード", card_name(cards()[0]) == "Echo")
check("再起動：ウィンドウの大きさ", root.winfo_width() == 1000, root.winfo_width())
app._on_close()
check("Tk のコールバックで例外なし（全体）", not tk_errors, "\n".join(tk_errors)[:2000])

# =====================================================================================
failed = [(s, n) for s, n, ok in results if not ok]
print(f"\n{len(results) - len(failed)}/{len(results)} passed")
print("作業フォルダー（画面の画像など）:", WORK)
for s, n in failed:
    print("  FAIL:", s, "/", n)
sys.exit(1 if failed else 0)
