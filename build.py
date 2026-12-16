"""配布用のZIPと、1ファイルにまとめたEXEを作る。

    python build.py            # 両方
    python build.py zip        # ZIPだけ
    python build.py exe        # 1ファイルのEXEだけ

1. 埋め込みのアイコンから .ico を作る
2. EXEに埋め込むバージョン情報を作る（バージョンは vrcwl/constants.py の APP_VERSION）
3. ZIP: PyInstaller でフォルダー型のEXEを作り、dist/VRCWorldLoader-<バージョン>.zip にまとめる
   （ウイルス対策ソフトに誤検知されにくい。おすすめの配り方）
4. EXE: 1ファイル型のEXEを dist/VRCWorldLoader-<バージョン>.exe に作る
   （手軽だが、起動のたびに一時フォルダーへ展開するため誤検知されやすく、起動も少し遅い）
UPX 圧縮は誤検知されやすいので、どちらも使わない。

誤検知対策: PyInstaller に付いてくる起動部分（bootloader）は誰でも同じもので、
マルウェアにも使われているため検出されやすい。そこで初回だけ build/venv に専用の環境を作り、
PyInstaller をソースから入れて起動部分をこのPCでビルドし直す（Visual Studio の
「C++ によるデスクトップ開発」が必要）。以降のビルドはその環境で行う。
    python build.py --stock    # 作り直さず、付属の起動部分のまま作る（コンパイラーが無いとき）

作業ファイルは build/、できあがりは dist/ に置く（どちらも Git の対象外）。
"""

import base64
import io
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.join(ROOT, "build")
DIST = os.path.join(ROOT, "dist")
NAME = "VRCWorldLoader"
VENV = os.path.join(BUILD, "venv")
VENV_PY = os.path.join(VENV, "Scripts", "python.exe")
VENV_READY = os.path.join(VENV, "bootloader-built.txt")
PYINSTALLER_VERSION = "6.22.3"  # 起動部分を作り直す PyInstaller のバージョン

sys.path.insert(0, ROOT)
from vrcwl.constants import APP_NAME, APP_VERSION  # noqa: E402
from vrcwl.icons import ICON_B64  # noqa: E402


def make_icon(path):
    from PIL import Image
    with Image.open(io.BytesIO(base64.b64decode(ICON_B64[256]))) as img:
        img.save(path, sizes=[(256, 256), (64, 64), (48, 48), (32, 32), (16, 16)])


def make_version_file(path):
    nums = [int(n) for n in APP_VERSION.split(".")] + [0] * 4
    ver = tuple(nums[:4])
    text = f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers={ver}, prodvers={ver}, mask=0x3f, flags=0x0,
                    OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[
    StringFileInfo([StringTable('041104B0', [
      StringStruct('ProductName', '{APP_NAME}'),
      StringStruct('FileDescription', '{APP_NAME}'),
      StringStruct('InternalName', '{NAME}'),
      StringStruct('OriginalFilename', '{NAME}.exe'),
      StringStruct('FileVersion', '{APP_VERSION}'),
      StringStruct('ProductVersion', '{APP_VERSION}')])]),
    VarFileInfo([VarStruct('Translation', [0x0411, 1200])])
  ]
)
"""
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def in_build_venv():
    return os.path.normcase(os.path.abspath(sys.prefix)) == os.path.normcase(VENV)


def setup_build_venv():
    """build/venv を作り、起動部分をソースからビルドした PyInstaller を入れる（初回だけ）。"""
    if os.path.exists(VENV_READY) and os.path.exists(VENV_PY):
        return
    import venv
    print("ビルド用の環境を作っています（初回だけ。数分かかります）...")
    if os.path.exists(VENV):
        shutil.rmtree(VENV)
    venv.create(VENV, with_pip=True)
    pip = [VENV_PY, "-m", "pip", "install", "--disable-pip-version-check"]
    subprocess.check_call(pip + ["Pillow>=9.1"])
    env = dict(os.environ, PYINSTALLER_COMPILE_BOOTLOADER="1")
    subprocess.check_call(pip + ["--no-binary", "pyinstaller", "--no-cache-dir",
                                 f"pyinstaller=={PYINSTALLER_VERSION}"], env=env)
    with open(VENV_READY, "w", encoding="utf-8") as f:
        f.write(f"pyinstaller {PYINSTALLER_VERSION} (bootloader built from source)\n")


def run_pyinstaller(kind, distpath, icon, version_file):
    import PyInstaller.__main__

    PyInstaller.__main__.run([
        os.path.join(ROOT, "VRCWorldLoader.py"),
        "--name", NAME,
        "--" + kind,         # onedir（フォルダー型）か onefile（1ファイル型）
        "--windowed",        # コンソール画面を出さない
        "--noupx",           # UPX 圧縮は誤検知されやすいので使わない
        "--exclude-module", "numpy",  # Pillow が任意で使うだけで、このアプリには不要（サイズ削減）
        "--icon", icon,
        "--version-file", version_file,
        "--workpath", os.path.join(BUILD, "pyinstaller-" + kind),
        "--specpath", os.path.join(BUILD, kind),
        "--distpath", distpath,
        "--noconfirm",
        "--clean",
    ])


def build_zip(icon, version_file):
    run_pyinstaller("onedir", DIST, icon, version_file)
    zip_base = os.path.join(DIST, f"{NAME}-{APP_VERSION}")
    if os.path.exists(zip_base + ".zip"):
        os.remove(zip_base + ".zip")
    shutil.make_archive(zip_base, "zip", root_dir=DIST, base_dir=NAME)
    return zip_base + ".zip"


def build_exe(icon, version_file):
    out_dir = os.path.join(BUILD, "onefile-dist")
    run_pyinstaller("onefile", out_dir, icon, version_file)
    target = os.path.join(DIST, f"{NAME}-{APP_VERSION}.exe")
    os.makedirs(DIST, exist_ok=True)
    os.replace(os.path.join(out_dir, NAME + ".exe"), target)
    return target


def main(argv):
    stock = "--stock" in argv
    argv = [a for a in argv if a != "--stock"]
    if not stock and not in_build_venv():
        try:
            setup_build_venv()
        except (subprocess.CalledProcessError, OSError) as e:
            sys.exit(f"\n起動部分のビルドに失敗しました: {e}\n"
                     "Visual Studio の「C++ によるデスクトップ開発」が入っているか確認してください。\n"
                     "作り直さずにビルドするなら: python build.py --stock")
        sys.exit(subprocess.call([VENV_PY, os.path.abspath(__file__)] + argv))

    targets = argv or ["zip", "exe"]
    unknown = [t for t in targets if t not in ("zip", "exe")]
    if unknown:
        sys.exit(f"不明な指定: {' '.join(unknown)}（zip / exe のどちらか）")

    os.makedirs(BUILD, exist_ok=True)
    icon = os.path.join(BUILD, NAME + ".ico")
    version_file = os.path.join(BUILD, "version_info.txt")
    make_icon(icon)
    make_version_file(version_file)

    results = []
    if "zip" in targets:
        results.append(("配布用ZIP", build_zip(icon, version_file)))
    if "exe" in targets:
        results.append(("1ファイルのEXE", build_exe(icon, version_file)))
    print()
    for label, path in results:
        print(f"{label}: {path}")


if __name__ == "__main__":
    main(sys.argv[1:])
