"""保存場所（ドキュメント\\VRCWorldLoader）の決定と、旧バージョンのファイルの引き継ぎ。"""

import os
import shutil
import sys

from .constants import CACHE_NAME, DATA_FOLDER_NAME, SETTINGS_NAME


def get_app_dir():
    """EXE または起動スクリプト（VRCWorldLoader.py）のあるフォルダー。"""
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    # このファイルは <アプリのフォルダー>/vrcwl/paths.py にある
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def get_documents_dir():
    """OneDrive等に移動されていても、Windowsが認識している実際のドキュメントの場所を返す。"""
    if sys.platform == "win32":
        try:
            import ctypes
            from ctypes import wintypes
            buf = ctypes.create_unicode_buffer(wintypes.MAX_PATH)
            # CSIDL_PERSONAL = 5, SHGFP_TYPE_CURRENT = 0
            if ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, buf) == 0 and buf.value:
                return buf.value
        except Exception:
            pass
    docs = os.path.join(os.path.expanduser("~"), "Documents")
    return docs if os.path.isdir(docs) else os.path.expanduser("~")


class DataPaths:
    """設定ファイルとサムネイルキャッシュの置き場所。

    通常は ドキュメント\\VRCWorldLoader。書き込めない場合はアプリの場所（fallback=True）。
    data_dir を渡すとその場所を使う（テスト用）。
    """

    def __init__(self, data_dir=None):
        self.app_dir = get_app_dir()
        if data_dir is None:
            self.data_dir, self.fallback = self._resolve_data_dir()
        else:
            self.data_dir, self.fallback = data_dir, False
        self.settings_path = os.path.join(self.data_dir, SETTINGS_NAME)
        self.cache_dir = os.path.join(self.data_dir, CACHE_NAME)

    def _resolve_data_dir(self):
        target = os.path.join(get_documents_dir(), DATA_FOLDER_NAME)
        try:
            os.makedirs(target, exist_ok=True)
            probe = os.path.join(target, ".write_test")
            with open(probe, "w", encoding="utf-8") as f:
                f.write("ok")
            os.remove(probe)
            return target, False
        except OSError:
            return self.app_dir, True  # 書き込めない場合は従来どおりアプリの場所

    def migrate_legacy_files(self):
        """旧バージョン（EXE/.pyと同じ場所）の設定とキャッシュを新しい場所へ引き継ぐ。"""
        if os.path.normcase(os.path.abspath(self.data_dir)) == os.path.normcase(os.path.abspath(self.app_dir)):
            return
        try:
            old_settings = os.path.join(self.app_dir, SETTINGS_NAME)
            if os.path.isfile(old_settings) and not os.path.exists(self.settings_path):
                shutil.copy2(old_settings, self.settings_path)
        except OSError:
            pass
        try:
            old_cache = os.path.join(self.app_dir, CACHE_NAME)
            if os.path.isdir(old_cache):
                os.makedirs(self.cache_dir, exist_ok=True)
                for name in os.listdir(old_cache):
                    src = os.path.join(old_cache, name)
                    dst = os.path.join(self.cache_dir, name)
                    if os.path.isfile(src) and not os.path.exists(dst):
                        shutil.move(src, dst)
        except OSError:
            pass
