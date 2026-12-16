"""検索フォルダー内のワールドファイル（.vrcw）の一覧と並び替え。"""

import os

from .utils import fav_key


class WorldLibrary:
    """見つかったワールドファイルと、その作成日時・更新日時・サイズ。"""

    def __init__(self):
        self.worlds = []
        self.meta = {}  # path -> (ctime, mtime, size)
        self.folder_missing = False

    def clear(self):
        self.worlds.clear()
        self.meta.clear()

    def scan(self, folder):
        """folder 以下（サブフォルダー含む）を探す。フォルダーが無ければ False。"""
        self.clear()
        if not os.path.isdir(folder):
            self.folder_missing = True
            return False
        self.folder_missing = False
        for current, _dirs, files in os.walk(folder):
            for filename in files:
                if filename.lower().endswith(".vrcw"):
                    path = os.path.join(current, filename)
                    self.worlds.append(path)
                    try:
                        st = os.stat(path)
                        self.meta[path] = (st.st_ctime, st.st_mtime, st.st_size)
                    except OSError:
                        self.meta[path] = (0, 0, 0)
        return True

    def get_meta(self, path):
        return self.meta.get(path, (0, 0, 0))

    def sorted(self, sort_key, descending, favorites, last_launched):
        def key_func(p):
            meta = self.get_meta(p)
            if sort_key == "added":
                return meta[0]
            if sort_key == "modified":
                return meta[1]
            if sort_key == "size":
                return meta[2]
            if sort_key == "launched":
                return last_launched.get(fav_key(p), 0)
            return os.path.basename(p).lower()

        items = sorted(self.worlds, key=key_func, reverse=descending)
        # お気に入りは常に上へ（それぞれの中では選択中の並び順を維持）
        favs = [p for p in items if fav_key(p) in favorites]
        rest = [p for p in items if fav_key(p) not in favorites]
        return favs + rest
