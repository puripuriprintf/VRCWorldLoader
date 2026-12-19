"""検索フォルダー内のワールドファイル（.vrcw）の一覧と並び替え。"""

import os

from .utils import fav_key


class WorldLibrary:
    """見つかったワールドファイルと、その作成日時・更新日時・サイズ。"""

    def __init__(self):
        self.worlds = []
        self.meta = {}  # path -> (ctime, mtime, size)
        self.folder_missing = False   # 検索フォルダーが 1 つも見つからない
        self.missing_folders = []     # 見つからなかった検索フォルダー

    def clear(self):
        self.worlds.clear()
        self.meta.clear()

    @staticmethod
    def _roots(folders):
        """探すフォルダー。同じフォルダーと、ほかのフォルダーの中にあるフォルダーは除く
        （サブフォルダーも探すので、二重に数えないため）。"""
        if isinstance(folders, str):
            folders = [folders]
        result = []
        for folder in folders:
            folder = os.path.normpath(folder.strip())
            key = fav_key(folder)
            if any(key == fav_key(r) or key.startswith(fav_key(r).rstrip("\\/") + os.sep)
                   for r in result):
                continue
            # 先に入れたフォルダーが、このフォルダーの中にあるなら入れ替える
            result = [r for r in result
                      if not fav_key(r).startswith(key.rstrip("\\/") + os.sep)]
            result.append(folder)
        return result

    def scan(self, folders):
        """folders（1 つのフォルダー、またはそのリスト）以下を、サブフォルダーも含めて探す。
        見つかったフォルダーが 1 つも無ければ False。"""
        self.clear()
        roots = self._roots(folders)
        self.missing_folders = [f for f in roots if not os.path.isdir(f)]
        found_any = False
        for folder in roots:
            if not os.path.isdir(folder):
                continue
            found_any = True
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
        self.folder_missing = not found_any
        return found_any

    def get_meta(self, path):
        return self.meta.get(path, (0, 0, 0))

    def sorted(self, sort_key, descending, is_favorite, last_launched):
        """is_favorite(path) と last_launched(path) は、ワールドの記録を引く関数。"""
        def key_func(p):
            meta = self.get_meta(p)
            if sort_key == "added":
                return meta[0]
            if sort_key == "modified":
                return meta[1]
            if sort_key == "size":
                return meta[2]
            if sort_key == "launched":
                return last_launched(p)
            return os.path.basename(p).lower()

        items = sorted(self.worlds, key=key_func, reverse=descending)
        # お気に入りは常に上へ（それぞれの中では選択中の並び順を維持）
        favs = [p for p in items if is_favorite(p)]
        rest = [p for p in items if not is_favorite(p)]
        return favs + rest
