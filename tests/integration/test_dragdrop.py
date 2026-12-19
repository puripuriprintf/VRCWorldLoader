"""ドラッグ＆ドロップ：WM_DROPFILES の中身（HDROP）からパスを取り出せるか（Windows のみ）。"""

import ctypes
import sys
import unittest

import tests.helpers  # noqa: F401  （vrcwl を読めるようにする）
from tests.helpers import TempDirTest


@unittest.skipUnless(sys.platform == "win32", "Windows only")
class DroppedFilesTest(unittest.TestCase):
    def make_hdrop(self, paths):
        """エクスプローラーがドロップのときに作るのと同じ形（DROPFILES + パスの並び）。"""
        from ctypes import wintypes

        class DROPFILES(ctypes.Structure):
            _fields_ = [("pFiles", wintypes.DWORD), ("pt", wintypes.POINT),
                        ("fNC", wintypes.BOOL), ("fWide", wintypes.BOOL)]

        payload = ("\0".join(paths) + "\0\0").encode("utf-16-le")
        k32 = ctypes.WinDLL("kernel32")
        k32.GlobalAlloc.restype = ctypes.c_void_p
        k32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
        k32.GlobalLock.restype = ctypes.c_void_p
        k32.GlobalLock.argtypes = [ctypes.c_void_p]
        k32.GlobalUnlock.argtypes = [ctypes.c_void_p]
        header = DROPFILES(ctypes.sizeof(DROPFILES), wintypes.POINT(0, 0), False, True)
        handle = k32.GlobalAlloc(0x0042, ctypes.sizeof(header) + len(payload))
        ptr = k32.GlobalLock(handle)
        ctypes.memmove(ptr, ctypes.byref(header), ctypes.sizeof(header))
        ctypes.memmove(ptr + ctypes.sizeof(header), payload, len(payload))
        k32.GlobalUnlock(handle)
        return handle

    def test_paths(self):
        from vrcwl.ui import dragdrop
        _user32, shell32, *_rest = dragdrop._api()
        paths = [r"C:\Worlds\カフェ.vrcw", r"D:\長い フォルダー\sub"]
        hdrop = self.make_hdrop(paths)
        try:
            self.assertEqual(dragdrop.dropped_files(shell32, hdrop), paths)
        finally:
            shell32.DragFinish(hdrop)


if __name__ == "__main__":
    unittest.main()


def shell_data_object(paths):
    """エクスプローラーがドラッグのときに作るのと同じ、ファイルの IDataObject
    （フォルダーの IShellFolder::GetUIObjectOf で作る）。paths は同じフォルダーにあること。"""
    from ctypes import wintypes
    from vrcwl.ui.dragdrop import _GUID, _vtable_call
    ole32, shell32 = ctypes.WinDLL("ole32"), ctypes.WinDLL("shell32")
    ole32.OleInitialize(None)
    shell32.SHParseDisplayName.argtypes = [wintypes.LPCWSTR, ctypes.c_void_p,
                                           ctypes.POINTER(ctypes.c_void_p), wintypes.ULONG,
                                           ctypes.c_void_p]
    shell32.SHBindToParent.argtypes = [ctypes.c_void_p, ctypes.c_void_p,
                                       ctypes.POINTER(ctypes.c_void_p),
                                       ctypes.POINTER(ctypes.c_void_p)]
    iid_folder = _GUID.parse("{000214E6-0000-0000-C000-000000000046}")  # IShellFolder
    folder, children = None, []
    for path in paths:
        pidl = ctypes.c_void_p()
        if shell32.SHParseDisplayName(path, None, ctypes.byref(pidl), 0, None) != 0:
            raise OSError("SHParseDisplayName failed: " + path)
        parent, last = ctypes.c_void_p(), ctypes.c_void_p()
        if shell32.SHBindToParent(pidl, ctypes.byref(iid_folder), ctypes.byref(parent),
                                  ctypes.byref(last)) != 0:
            raise OSError("SHBindToParent failed: " + path)
        folder = folder or parent.value
        children.append(last.value)
    array = (ctypes.c_void_p * len(children))(*children)
    obj = ctypes.c_void_p()
    iid_data = _GUID.parse("{0000010E-0000-0000-C000-000000000046}")  # IDataObject
    get_ui_object = _vtable_call(folder, 10, ctypes.c_long, ctypes.c_void_p, wintypes.UINT,
                                 ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
                                 ctypes.POINTER(ctypes.c_void_p))
    if get_ui_object(None, len(children), array, ctypes.byref(iid_data), None,
                     ctypes.byref(obj)) != 0:
        raise OSError("GetUIObjectOf failed")
    return obj.value


@unittest.skipUnless(sys.platform == "win32", "Windows only")
class DropTargetTest(TempDirTest):
    """IDropTarget を COM の呼び方（関数表）でそのまま呼んで、出来事と効果を確かめる。"""

    def setUp(self):
        super().setUp()
        import queue
        from vrcwl.ui import dragdrop
        self.dd = dragdrop
        self.events = queue.SimpleQueue()
        _user32, shell32, *_rest = dragdrop._api()
        self.target = dragdrop.DropTarget(None, self.events, shell32)

    def call(self, index, *args):
        from ctypes import wintypes  # noqa: F401
        types = {3: (ctypes.c_void_p, ctypes.c_uint32, ctypes.c_uint64,
                     ctypes.POINTER(ctypes.c_uint32)),
                 4: (ctypes.c_uint32, ctypes.c_uint64, ctypes.POINTER(ctypes.c_uint32)),
                 5: (),
                 6: (ctypes.c_void_p, ctypes.c_uint32, ctypes.c_uint64,
                     ctypes.POINTER(ctypes.c_uint32))}[index]
        return self.dd._vtable_call(self.target.pointer.value, index, ctypes.c_long,
                                    *types)(*args)

    def drag(self, paths, allowed=7):
        data = shell_data_object(paths)
        effect = ctypes.c_uint32(allowed)
        point = (200 << 32) | 100
        self.assertEqual(self.call(3, data, 0, point, ctypes.byref(effect)), 0)
        entered = effect.value
        effect.value = allowed
        self.call(4, 0, point, ctypes.byref(effect))
        return data, entered, effect.value

    def test_query_interface(self):
        from vrcwl.ui.dragdrop import IID_IDROPTARGET, _GUID
        out = ctypes.c_void_p()
        qi = self.dd._vtable_call(self.target.pointer.value, 0, ctypes.c_long,
                                  ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p))
        iid = _GUID.parse(IID_IDROPTARGET)
        self.assertEqual(qi(ctypes.byref(iid), ctypes.byref(out)), 0)
        self.assertEqual(out.value, self.target.pointer.value)
        other = _GUID.parse("{0000010E-0000-0000-C000-000000000046}")
        self.assertNotEqual(qi(ctypes.byref(other), ctypes.byref(out)), 0)

    def test_world_file_is_accepted_and_dropped(self):
        world = self.make_file("Cafe.vrcw")
        data, entered, over = self.drag([world])
        self.assertEqual((entered, over), (self.dd.DROPEFFECT_COPY, self.dd.DROPEFFECT_COPY))
        self.assertEqual(self.events.get_nowait(), ("enter", [world]))
        effect = ctypes.c_uint32(7)
        self.call(6, data, 0, (200 << 32) | 100, ctypes.byref(effect))
        self.assertEqual(self.events.get_nowait(), ("drop", [world]))

    def test_folder_is_accepted(self):
        folder = self.make_dir("Worlds")
        _data, entered, _over = self.drag([folder])
        self.assertEqual(entered, self.dd.DROPEFFECT_COPY)

    def test_link_only_source(self):
        world = self.make_file("Cafe.vrcw")
        _data, entered, _over = self.drag([world], allowed=self.dd.DROPEFFECT_LINK)
        self.assertEqual(entered, self.dd.DROPEFFECT_LINK)

    def test_other_files_are_refused(self):
        note = self.make_file("note.txt")
        _data, entered, over = self.drag([note])
        self.assertEqual((entered, over), (self.dd.DROPEFFECT_NONE, self.dd.DROPEFFECT_NONE))
        self.assertEqual(self.events.get_nowait(), ("enter", [note]))
        self.call(5)
        self.assertEqual(self.events.get_nowait(), ("leave", None))

    def test_two_worlds_are_refused(self):
        a, b = self.make_file("A.vrcw"), self.make_file("B.vrcw")
        _data, entered, _over = self.drag([a, b])
        self.assertEqual(entered, self.dd.DROPEFFECT_NONE)


class ClassifyTest(TempDirTest):
    def test_classify_and_accepts(self):
        from vrcwl.ui.dragdrop import accepts, classify_paths
        world = self.make_file("A.VRCW")
        other = self.make_file("B.vrcw")
        folder = self.make_dir("dir")
        note = self.make_file("n.txt")
        fake_dir = self.make_dir("x.vrcw")  # フォルダーの名前が .vrcw で終わっていてもワールドではない
        self.assertEqual(classify_paths([world, folder, note, fake_dir]), ([world], [folder, fake_dir]))
        self.assertTrue(accepts([world]))
        self.assertTrue(accepts([folder]))
        self.assertTrue(accepts([world, other, folder]))
        self.assertFalse(accepts([world, other]))
        self.assertFalse(accepts([note]))
        self.assertFalse(accepts([]))
