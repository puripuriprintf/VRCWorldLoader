"""配布用のZIPを作る。

    python build.py

1. 埋め込みのアイコンから .ico を作る
2. EXEに埋め込むバージョン情報を作る（バージョンは vrcwl/constants.py の APP_VERSION）
3. PyInstaller でフォルダー型のEXEを作る
   （ウイルス対策ソフトの誤検知を減らすため、1ファイル型と UPX 圧縮は使わない）
4. dist/VRCWorldLoader フォルダーを dist/VRCWorldLoader-<バージョン>.zip にまとめる

作業ファイルは build/、できあがりは dist/ に置く（どちらも Git の対象外）。
"""

import base64
import io
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.join(ROOT, "build")
DIST = os.path.join(ROOT, "dist")
NAME = "VRCWorldLoader"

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


def main():
    import PyInstaller.__main__

    os.makedirs(BUILD, exist_ok=True)
    icon = os.path.join(BUILD, NAME + ".ico")
    version_file = os.path.join(BUILD, "version_info.txt")
    make_icon(icon)
    make_version_file(version_file)

    PyInstaller.__main__.run([
        os.path.join(ROOT, "VRCWorldLoader.py"),
        "--name", NAME,
        "--onedir",          # フォルダー型（1ファイル型は誤検知されやすい）
        "--windowed",        # コンソール画面を出さない
        "--noupx",           # UPX 圧縮も誤検知されやすいので使わない
        "--exclude-module", "numpy",  # Pillow が任意で使うだけで、このアプリには不要（サイズ削減）
        "--icon", icon,
        "--version-file", version_file,
        "--workpath", os.path.join(BUILD, "pyinstaller"),
        "--specpath", BUILD,
        "--distpath", DIST,
        "--noconfirm",
        "--clean",
    ])

    zip_base = os.path.join(DIST, f"{NAME}-{APP_VERSION}")
    if os.path.exists(zip_base + ".zip"):
        os.remove(zip_base + ".zip")
    shutil.make_archive(zip_base, "zip", root_dir=DIST, base_dir=NAME)
    print(f"\n配布用ZIP: {zip_base}.zip")


if __name__ == "__main__":
    main()
