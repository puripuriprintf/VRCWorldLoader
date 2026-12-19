"""画面を出さないテストの共通部分（一時フォルダーとファイルの用意）。"""

import os
import shutil
import sys
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO not in sys.path:
    sys.path.insert(0, REPO)


class TempDirTest(unittest.TestCase):
    """テストごとに空の一時フォルダー（self.tmp）を作り、終わったら消す。"""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="vrcwl_unit_")
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def path(self, *parts):
        return os.path.join(self.tmp, *parts)

    def make_file(self, *parts, data=b"x", size=None):
        """ファイルを作ってパスを返す。size を渡すと、その大きさのランダムな中身にする。"""
        path = self.path(*parts)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(os.urandom(size) if size is not None else data)
        return path

    def make_dir(self, *parts):
        path = self.path(*parts)
        os.makedirs(path, exist_ok=True)
        return path
