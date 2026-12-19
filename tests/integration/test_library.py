"""ワールドファイルの読み込み（複数の検索フォルダー）と並び替え。"""

import os

from tests.helpers import TempDirTest

from vrcwl.library import WorldLibrary


class LibraryTest(TempDirTest):
    def test_several_folders(self):
        a = self.make_file("one", "A.vrcw")
        b = self.make_file("two", "sub", "B.VRCW")
        self.make_file("two", "note.txt")
        lib = WorldLibrary()
        self.assertTrue(lib.scan([self.path("one"), self.path("two")]))
        self.assertEqual(sorted(lib.worlds), sorted([a, b]))
        self.assertFalse(lib.folder_missing)
        self.assertEqual(lib.missing_folders, [])

    def test_nested_and_duplicate_folders_counted_once(self):
        self.make_file("one", "A.vrcw")
        self.make_file("one", "sub", "B.vrcw")
        lib = WorldLibrary()
        lib.scan([self.path("one", "sub"), self.path("one"), self.path("ONE")])
        self.assertEqual(len(lib.worlds), 2)

    def test_missing_folders(self):
        self.make_file("one", "A.vrcw")
        gone = self.path("gone")
        lib = WorldLibrary()
        self.assertTrue(lib.scan([self.path("one"), gone]))
        self.assertEqual(lib.missing_folders, [gone])
        self.assertFalse(lib.folder_missing)
        self.assertFalse(lib.scan([gone]))
        self.assertTrue(lib.folder_missing)
        self.assertEqual(lib.worlds, [])

    def test_single_folder_string(self):
        a = self.make_file("one", "A.vrcw")
        lib = WorldLibrary()
        self.assertTrue(lib.scan(self.path("one")))
        self.assertEqual(lib.worlds, [a])

    def test_sorted_with_record_functions(self):
        paths = [self.make_file("w", n + ".vrcw", data=b"x" * (i + 1))
                 for i, n in enumerate(["c", "a", "b"])]
        lib = WorldLibrary()
        lib.scan(self.path("w"))
        names = lambda items: [os.path.basename(p)[0] for p in items]
        none = lambda _p: False
        self.assertEqual(names(lib.sorted("name", False, none, lambda _p: 0)), ["a", "b", "c"])
        self.assertEqual(names(lib.sorted("size", True, none, lambda _p: 0)), ["b", "a", "c"])
        launched = {paths[0]: 5, paths[2]: 9}
        self.assertEqual(names(lib.sorted("launched", True, none,
                                          lambda p: launched.get(p, 0)))[:2], ["b", "c"])
        fav = lambda p: p == paths[2]  # お気に入りは並び順に関係なく上へ
        self.assertEqual(names(lib.sorted("name", False, fav, lambda _p: 0)), ["b", "a", "c"])

    def test_extensions_and_sort_orders(self):
        spec = [("b_world.vrcw", 300, 100, 200), ("A_World.VRCW", 100, 300, 100),
                (os.path.join("sub", "c world.vrcw"), 200, 200, 300),
                (os.path.join("sub", "deep", "d.vrcw"), 50, 50, 50)]
        for name, size, *_ in spec:
            self.make_file("lib", name, data=b"x" * size)
        self.make_file("lib", "note.txt")
        lib = WorldLibrary()
        self.assertTrue(lib.scan(self.path("lib")))
        by = {os.path.basename(p): p for p in lib.worlds}
        self.assertEqual(sorted(by), ["A_World.VRCW", "b_world.vrcw", "c world.vrcw", "d.vrcw"])
        for name, _size, ct, mt in spec:
            p = by[os.path.basename(name)]
            os.utime(p, (mt, mt))
            lib.meta[p] = (ct, mt, lib.meta[p][2])  # 作成日時はテスト用に差し替え

        def order(key, desc):
            return [os.path.basename(p) for p in lib.sorted(key, desc, lambda _p: False, lambda _p: 0)]

        self.assertEqual(order("name", False), ["A_World.VRCW", "b_world.vrcw", "c world.vrcw", "d.vrcw"])
        self.assertEqual(order("name", True), ["d.vrcw", "c world.vrcw", "b_world.vrcw", "A_World.VRCW"])
        self.assertEqual(order("added", True)[0], "A_World.VRCW")
        self.assertEqual(order("size", True), ["b_world.vrcw", "c world.vrcw", "A_World.VRCW", "d.vrcw"])

    def test_meta_of_unknown_file(self):
        self.assertEqual(WorldLibrary().get_meta("zzz"), (0, 0, 0))
