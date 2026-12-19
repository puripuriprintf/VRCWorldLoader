"""自動更新：新しい版をダウンロードして確かめ、差し替えて起動し直す。

配布した EXE（1 ファイル型）と ZIP（フォルダー型）のときだけ使える。Python から動かしているときや、
アプリの場所に書き込めないとき（Program Files など）は使わず、リリースのページを開く。

- EXE：動いている EXE は上書きできないが名前は変えられるので、今の EXE を「<名前>.old」にして
  新しい EXE を置き、起動し直す。新しい版は起動したあと、古い EXE を消す（CLEANUP_ARG）
- ZIP：新しい版を一時フォルダーに展開し、その中の新しい EXE を APPLY_ARG 付きで起動してから閉じる。
  新しい EXE は、このアプリが閉じるのを待ってから、アプリのフォルダーの EXE と _internal を入れ替え、
  入れ替えたアプリを CLEANUP_ARG 付きで起動する。失敗したら元に戻し、FAILED_ARG 付きで起動する

コマンドラインの引数（APPLY_ARG など）は、古い版が新しい版を呼ぶ約束なので、後の版でも変えないこと。
ダウンロードしたファイルは、GitHub が出す SHA-256 と大きさで確かめる（ハッシュが無いリリースは使わない）。
"""

import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
import zipfile

from .constants import APP_VERSION

APPLY_ARG = "--vrcwl-apply-update"    # ZIP 版：<差し替える EXE> <待つプロセス ID> <一時フォルダー>
CLEANUP_ARG = "--vrcwl-updated"       # 更新のあとの起動：<消すファイル・フォルダー>...
FAILED_ARG = "--vrcwl-update-failed"  # 更新に失敗したあとの起動
STAGING_PREFIX = "vrcwl_update_"      # ダウンロードと展開に使う一時フォルダーの名前の頭
OLD_SUFFIX = ".old"                   # 差し替えた古いファイルの名前の終わり
WAIT_SECONDS = 60                     # 古いアプリが閉じるのを待つ長さ
APP_NAME = "VRCWorldLoader"


class UpdateError(Exception):
    """更新できなかった（理由は画面に出す）。"""


# ---- 使えるかどうか --------------------------------------------------------------
def install_kind():
    """"exe"（1 ファイル型）・"zip"（フォルダー型）、Python から動かしているときは None。"""
    if not getattr(sys, "frozen", False):
        return None
    exe_dir = os.path.normcase(os.path.dirname(os.path.abspath(sys.executable)))
    bundle = os.path.normcase(os.path.abspath(getattr(sys, "_MEIPASS", "")))
    # フォルダー型は、展開先（_MEIPASS）が EXE と同じフォルダーの中（_internal）にある
    return "zip" if bundle.startswith(exe_dir + os.sep) else "exe"


def asset_name(kind, version):
    return f"{APP_NAME}-{version}.{'exe' if kind == 'exe' else 'zip'}"


def folder_writable(folder):
    try:
        fd, path = tempfile.mkstemp(prefix=".vrcwl_write_test_", dir=folder)
        os.close(fd)
        os.remove(path)
        return True
    except OSError:
        return False


def updatable_asset(release, kind=None, exe=None):
    """この release で自動更新できるなら、使う添付ファイル（Asset）。できなければ None。"""
    kind = install_kind() if kind is None else kind
    if kind is None or release is None:
        return None
    asset = release.assets.get(asset_name(kind, release.version))
    if asset is None or not asset.sha256:
        return None
    exe = exe or sys.executable
    if not folder_writable(os.path.dirname(os.path.abspath(exe))):
        return None
    return asset


# ---- ダウンロード ----------------------------------------------------------------
def download(asset, folder, progress=None, timeout=30, chunk=256 * 1024):
    """asset を folder にダウンロードし、大きさと SHA-256 を確かめてパスを返す。
    progress(読んだバイト数, 全体) を途中で呼ぶ（裏のスレッドから）。"""
    path = os.path.join(folder, asset.name)
    req = urllib.request.Request(asset.url, headers={"User-Agent": f"VRCWorldLoader/{APP_VERSION}"})
    digest, done = hashlib.sha256(), 0
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp, open(path, "wb") as f:
            while True:
                data = resp.read(chunk)
                if not data:
                    break
                done += len(data)
                if done > asset.size:
                    raise UpdateError("size")
                digest.update(data)
                f.write(data)
                if progress:
                    progress(done, asset.size)
    except UpdateError:
        raise
    except (OSError, ValueError) as exc:
        raise UpdateError(str(exc)) from exc
    if done != asset.size:
        raise UpdateError("size")
    if digest.hexdigest() != asset.sha256:
        raise UpdateError("sha256")
    return path


def extract_zip(path, folder):
    """ZIP 版を展開し、中の EXE のパスを返す（ZIP の中は「VRCWorldLoader/」フォルダー）。"""
    try:
        with zipfile.ZipFile(path) as zf:
            for name in zf.namelist():
                parts = name.replace("\\", "/").split("/")
                if name.startswith(("/", "\\")) or ":" in name or ".." in parts:
                    raise UpdateError("zip")
            zf.extractall(folder)
    except (OSError, zipfile.BadZipFile) as exc:
        raise UpdateError(str(exc)) from exc
    exe = os.path.join(folder, APP_NAME, APP_NAME + ".exe")
    if not os.path.isfile(exe):
        raise UpdateError("zip")
    return exe


def new_staging():
    return tempfile.mkdtemp(prefix=STAGING_PREFIX)


# ---- 差し替えと起動し直し --------------------------------------------------------
def spawn(args):
    """新しいプロセスとして起動する（PyInstaller の展開先などを引き継がない）。"""
    env = dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1")
    flags = 0
    if sys.platform == "win32":
        flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    subprocess.Popen(args, env=env, close_fds=True, creationflags=flags,
                     cwd=os.path.dirname(os.path.abspath(args[0])))


def replace_exe(new_exe, exe=None):
    """1 ファイル型：今の EXE を「.old」にして、新しい EXE を置く。戻り値は古い EXE の場所。"""
    exe = os.path.abspath(exe or sys.executable)
    old = exe + OLD_SUFFIX
    if os.path.exists(old):
        try:
            os.remove(old)
        except OSError:  # 前の更新の古い EXE がまだ動いているなど
            old = f"{exe}.{os.getpid()}{OLD_SUFFIX}"
    try:
        os.replace(exe, old)
    except OSError as exc:
        raise UpdateError(str(exc)) from exc
    try:
        shutil.copy2(new_exe, exe)
    except OSError as exc:
        try:
            if os.path.exists(exe):
                os.remove(exe)
            os.replace(old, exe)
        except OSError:
            pass
        raise UpdateError(str(exc)) from exc
    return old


def start_update(kind, downloaded, staging, exe=None):
    """ダウンロードを確かめたあと、差し替えを始める（このあとアプリを閉じる）。"""
    exe = os.path.abspath(exe or sys.executable)
    if kind == "exe":
        old = replace_exe(downloaded, exe)
        spawn([exe, CLEANUP_ARG, old, staging])
    else:
        staged_exe = extract_zip(downloaded, staging)
        spawn([staged_exe, APPLY_ARG, exe, str(os.getpid()), staging])


def wait_for_exit(pid, seconds=WAIT_SECONDS):
    """プロセス pid が終わるまで待つ（Windows）。終わったら True。"""
    if sys.platform != "win32":
        return True
    import ctypes
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.OpenProcess.restype = ctypes.c_void_p
    kernel32.OpenProcess.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32]
    kernel32.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
    handle = kernel32.OpenProcess(0x00100000, False, pid)  # SYNCHRONIZE
    if not handle:
        return True  # もう終わっている
    try:
        return kernel32.WaitForSingleObject(handle, int(seconds * 1000)) == 0
    finally:
        kernel32.CloseHandle(handle)


def retry(fn, seconds=10):
    """ファイルがまだ使われているときのために、しばらく繰り返す。"""
    deadline = time.time() + seconds
    while True:
        try:
            return fn()
        except OSError:
            if time.time() > deadline:
                raise
            time.sleep(0.2)


def apply_folder_update(target_exe, source_dir, pid):
    """フォルダー型：source_dir（新しい版）の中身で target_exe のフォルダーを入れ替える。
    戻り値は消してよい古いファイルのリスト。失敗したら元に戻して UpdateError。"""
    wait_for_exit(pid)
    target_dir = os.path.dirname(os.path.abspath(target_exe))
    source_exe = APP_NAME + ".exe"
    replaced, added = [], []
    try:
        for name in sorted(os.listdir(source_dir)):
            src = os.path.join(source_dir, name)
            dst = target_exe if name.lower() == source_exe.lower() else os.path.join(target_dir, name)
            if os.path.exists(dst):
                old = dst + OLD_SUFFIX
                if os.path.exists(old):
                    retry(lambda o=old: remove_path(o))
                retry(lambda d=dst, o=old: os.replace(d, o))
                replaced.append(dst)
            else:
                added.append(dst)
            if os.path.isdir(src):
                shutil.copytree(src, dst)
            else:
                shutil.copy2(src, dst)
    except (OSError, shutil.Error) as exc:
        for dst in added + replaced:  # 元に戻す
            try:
                remove_path(dst)
            except OSError:
                pass
        for dst in replaced:
            try:
                os.replace(dst + OLD_SUFFIX, dst)
            except OSError:
                pass
        raise UpdateError(str(exc)) from exc
    return [dst + OLD_SUFFIX for dst in replaced]


def remove_path(path):
    if os.path.isdir(path) and not os.path.islink(path):
        shutil.rmtree(path)
    elif os.path.exists(path):
        os.remove(path)


def safe_to_remove(path, exe=None):
    """消してよいものか：アプリの場所の「.old」か、一時フォルダーの更新用フォルダーだけ。"""
    path = os.path.abspath(path)
    exe_dir = os.path.dirname(os.path.abspath(exe or sys.executable))
    if os.path.dirname(path).lower() == exe_dir.lower() and path.lower().endswith(OLD_SUFFIX):
        return True
    temp = os.path.abspath(tempfile.gettempdir())
    return (os.path.dirname(path).lower() == temp.lower()
            and os.path.basename(path).startswith(STAGING_PREFIX))


def cleanup_later(paths, exe=None, seconds=WAIT_SECONDS):
    """古いファイルと一時フォルダーを、使われなくなったら裏で消す。"""
    targets = [p for p in paths if safe_to_remove(p, exe)]

    def run():
        deadline = time.time() + seconds
        left = list(targets)
        while left and time.time() < deadline:
            for path in list(left):
                try:
                    remove_path(path)
                    left.remove(path)
                except OSError:
                    pass
            if left:
                time.sleep(0.5)

    thread = threading.Thread(target=run, name="update-cleanup", daemon=True)
    thread.start()
    return thread


def handle_command_line(argv):
    """起動したときの引数を見る。戻り値は "applied"（差し替えだけして終わる）・"updated"（更新のあと）・
    "failed"（更新に失敗したあと）・None（ふつうの起動）。"""
    if len(argv) >= 4 and argv[0] == APPLY_ARG:
        target_exe, pid, staging = argv[1], argv[2], argv[3]
        try:
            old = apply_folder_update(target_exe, os.path.dirname(os.path.abspath(sys.executable)),
                                      int(pid))
        except (UpdateError, ValueError):
            spawn([target_exe, FAILED_ARG, staging])
        else:
            spawn([target_exe, CLEANUP_ARG, *old, staging])
        return "applied"
    if argv and argv[0] == CLEANUP_ARG:
        cleanup_later(argv[1:])
        return "updated"
    if argv and argv[0] == FAILED_ARG:
        cleanup_later(argv[1:])
        return "failed"
    return None
