"""VRChat の起動と、起動前の解像度設定（レジストリ / Unity PlayerPrefs）の書き込み。"""

import os
import random
import re
import subprocess
from urllib.parse import quote

from .constants import FULLSCREEN_OFF_VALUE, FULLSCREEN_ON_VALUE, VRC_REG_PATH


def unity_pref_name(key):
    """Unity PlayerPrefs がWindowsレジストリに保存する際の値名（キー名_h<ハッシュ>）。"""
    h = 5381
    for c in key.encode("utf-8"):
        h = ((h * 33) ^ c) & 0xFFFFFFFF
    return f"{key}_h{h}"


def is_vrchat_running():
    try:
        out = subprocess.run(
            ["tasklist", "/FI", "IMAGENAME eq VRChat.exe", "/NH"],
            capture_output=True, text=True, errors="ignore", timeout=8,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return "vrchat.exe" in out.stdout.lower()
    except Exception:
        return False


def apply_resolution_to_registry(cfg):
    """解像度設定をVRChatのレジストリへ書き込む。戻り値: (成功したか, エラー文字列)"""
    try:
        import winreg
    except ImportError:
        return False, "winreg is not available on this OS"
    try:
        key = winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, VRC_REG_PATH, 0,
                                 winreg.KEY_SET_VALUE | winreg.KEY_QUERY_VALUE)
    except OSError as exc:
        return False, str(exc)
    try:
        # 既存の値名（ハッシュ付き）をそのまま使う。無ければ計算した名前を使う。
        existing = {}
        index = 0
        while True:
            try:
                name = winreg.EnumValue(key, index)[0]
            except OSError:
                break
            existing[name.rsplit("_h", 1)[0]] = name
            index += 1

        def put(base, value):
            name = existing.get(base) or unity_pref_name(base)
            winreg.SetValueEx(key, name, 0, winreg.REG_DWORD, int(value) & 0xFFFFFFFF)

        if cfg["width"] > 0 and cfg["height"] > 0:
            put("Screenmanager Resolution Width", cfg["width"])
            put("Screenmanager Resolution Height", cfg["height"])
            put("Screenmanager Resolution Window Width", cfg["width"])
            put("Screenmanager Resolution Window Height", cfg["height"])
            put("Screenmanager Resolution Use Native", 0)
        put("Screenmanager Fullscreen mode",
            FULLSCREEN_ON_VALUE if cfg["fullscreen"] else FULLSCREEN_OFF_VALUE)
        if cfg["monitor"] >= 1:
            put("UnitySelectMonitor", cfg["monitor"] - 1)
        if cfg["pos_x"] is not None:
            put("Screenmanager Window Position X", cfg["pos_x"])
        if cfg["pos_y"] is not None:
            put("Screenmanager Window Position Y", cfg["pos_y"])
        return True, ""
    except OSError as exc:
        return False, str(exc)
    finally:
        winreg.CloseKey(key)


def parse_launch_args(text):
    """起動引数欄の文字列を引数リストへ。--url / --profile はアプリが管理するため除外。
    空白で区切り、"..." で囲んだ部分は空白を含んで1つの引数として扱う（Windowsの慣例）。"""
    result = []
    for token in re.findall(r'(?:[^\s"]|"[^"]*")+', (text or "").strip()):
        token = token.replace('"', "")
        lowered = token.lower()
        if not token or lowered.startswith("--url") or lowered.startswith("--profile"):
            continue
        result.append(token)
    return result


class VRChatLauncher:
    """ワールドファイルを指定して VRChat を起動する。"""

    @staticmethod
    def build_args(exe, world_path, profile, mode_key, extra_args_text):
        normalized_path = world_path.replace("\\", "/")
        file_url = "file:///" + quote(normalized_path, safe="/:")
        room_id = f"{10000 + random.randint(0, 32767)}{10000 + random.randint(0, 32767)}"
        launch_url = f"--url=create?roomId={room_id}&hidden=true&name=BuildAndRun&url={file_url}"

        args = [exe, f"--profile={profile}"]
        if mode_key == "desktop":
            args.append("--no-vr")
        args.extend(parse_launch_args(extra_args_text))
        args.append(launch_url)
        return args

    @staticmethod
    def start(args):
        """起動する（失敗すると OSError）。"""
        exe = args[0]
        subprocess.Popen(args, cwd=os.path.dirname(exe) or None)
