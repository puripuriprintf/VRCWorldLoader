"""エクスプローラーからのドラッグ＆ドロップ（Windows）。

tkinter だけではファイルのドロップを受け取れないため、Windows の仕組みを直接使う。

1. OLE のドロップ先（IDropTarget）をウィンドウに登録する（RegisterDragDrop）。
   ドラッグがウィンドウに入った・上を動いた・出た・落とされた、をそれぞれ受け取れるので、
   ドラッグ中に「ここに落とせる」ことを画面に出せる。ドラッグの絵（エクスプローラーと
   同じ半透明のアイコン）も IDropTargetHelper で表示する
2. OLE の登録に失敗したときは、代わりに WM_DROPFILES で受け取る（DragAcceptFiles と
   ウィンドウの処理の差し替え）。OLE を使えるときは DragAcceptFiles を呼ばない
   （呼ぶと、OLE で「落とせない」と答えたものまで WM_DROPFILES で届いてしまう）

どちらの処理も、Tk のイベントループの途中（tkinter が GIL を手放している間）に呼ばれる。
そこから tkinter を呼ぶとスレッドの状態が壊れて落ちるため、出来事はキューに入れるだけにし、
Tk のタイマー（after）で取り出して画面に伝える。
"""

import ctypes
import os
import queue
import sys

WM_DROPFILES = 0x0233
GWLP_WNDPROC = -4
POLL_MS = 40  # 出来事を取り出す間隔（ドラッグ中の表示が遅れて見えない程度）

CF_HDROP = 15
TYMED_HGLOBAL = 1
DVASPECT_CONTENT = 1
DROPEFFECT_NONE, DROPEFFECT_COPY, DROPEFFECT_LINK = 0, 1, 4
S_OK, E_NOINTERFACE = 0, 0x80004002
IID_IUNKNOWN = "{00000000-0000-0000-C000-000000000046}"
IID_IDROPTARGET = "{00000122-0000-0000-C000-000000000046}"
CLSID_DRAGDROPHELPER = "{4657278A-411B-11D2-839A-00C04FD918D0}"
IID_IDROPTARGETHELPER = "{4657278B-411B-11D2-839A-00C04FD918D0}"

_keep = []  # 登録した処理や COM の部品（Python 側の関数が消されないように持っておく）


# ---- 落とされたものの見分け ---------------------------------------------------
def classify_paths(paths):
    """(ワールドファイルのリスト, フォルダーのリスト)。それ以外のものは含めない。"""
    worlds = [p for p in paths if p.lower().endswith(".vrcw") and os.path.isfile(p)]
    folders = [p for p in paths if os.path.isdir(p)]
    return worlds, folders


def accepts(paths):
    """落とせば何かが起きるか（フォルダーがある、またはワールドファイルがちょうど 1 つ）。"""
    worlds, folders = classify_paths(paths)
    return bool(folders) or len(worlds) == 1


# ---- Windows の関数 -------------------------------------------------------------
def _api():
    from ctypes import wintypes
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    shell32 = ctypes.WinDLL("shell32", use_last_error=True)
    lresult = ctypes.c_ssize_t
    wndproc = ctypes.WINFUNCTYPE(lresult, wintypes.HWND, wintypes.UINT,
                                 wintypes.WPARAM, wintypes.LPARAM)
    set_long = user32.SetWindowLongPtrW
    set_long.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_void_p]
    set_long.restype = ctypes.c_void_p
    call_proc = user32.CallWindowProcW
    call_proc.argtypes = [ctypes.c_void_p, wintypes.HWND, wintypes.UINT,
                          wintypes.WPARAM, wintypes.LPARAM]
    call_proc.restype = lresult
    shell32.DragAcceptFiles.argtypes = [wintypes.HWND, wintypes.BOOL]
    shell32.DragAcceptFiles.restype = None
    shell32.DragQueryFileW.argtypes = [ctypes.c_void_p, wintypes.UINT,
                                       wintypes.LPWSTR, wintypes.UINT]
    shell32.DragQueryFileW.restype = wintypes.UINT
    shell32.DragFinish.argtypes = [ctypes.c_void_p]
    shell32.DragFinish.restype = None
    return user32, shell32, wndproc, set_long, call_proc


def dropped_files(shell32, hdrop):
    """HDROP（WM_DROPFILES の wParam や、ドラッグの中身の CF_HDROP）からパスのリストを出す。"""
    count = shell32.DragQueryFileW(hdrop, 0xFFFFFFFF, None, 0)
    paths = []
    for i in range(count):
        length = shell32.DragQueryFileW(hdrop, i, None, 0)
        buf = ctypes.create_unicode_buffer(length + 1)
        shell32.DragQueryFileW(hdrop, i, buf, length + 1)
        paths.append(buf.value)
    return paths


class _GUID(ctypes.Structure):
    _fields_ = [("Data1", ctypes.c_uint32), ("Data2", ctypes.c_uint16),
                ("Data3", ctypes.c_uint16), ("Data4", ctypes.c_ubyte * 8)]

    @classmethod
    def parse(cls, text):
        guid = cls()
        ctypes.WinDLL("ole32").CLSIDFromString(ctypes.c_wchar_p(text), ctypes.byref(guid))
        return guid

    def __eq__(self, other):
        return bytes(self) == bytes(other)


class _FORMATETC(ctypes.Structure):
    _fields_ = [("cfFormat", ctypes.c_ushort), ("ptd", ctypes.c_void_p),
                ("dwAspect", ctypes.c_uint32), ("lindex", ctypes.c_long),
                ("tymed", ctypes.c_uint32)]


class _STGMEDIUM(ctypes.Structure):
    _fields_ = [("tymed", ctypes.c_uint32), ("hGlobal", ctypes.c_void_p),
                ("pUnkForRelease", ctypes.c_void_p)]


class _POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


def _vtable_call(obj, index, restype, *argtypes):
    """COM の部品 obj（ポインター）の index 番目の処理を、呼べる関数にする。"""
    vtbl = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    proto = ctypes.WINFUNCTYPE(restype, ctypes.c_void_p, *argtypes)
    func = proto(vtbl[index])
    return lambda *args: func(obj, *args)


def data_object_files(data_object, shell32):
    """ドラッグの中身（IDataObject）にあるファイルのパス。ファイルでなければ空のリスト。"""
    ole32 = ctypes.WinDLL("ole32")
    fmt = _FORMATETC(CF_HDROP, None, DVASPECT_CONTENT, -1, TYMED_HGLOBAL)
    medium = _STGMEDIUM()
    get_data = _vtable_call(data_object, 3, ctypes.c_long, ctypes.c_void_p, ctypes.c_void_p)
    if get_data(ctypes.byref(fmt), ctypes.byref(medium)) != S_OK:
        return []
    try:
        return dropped_files(shell32, medium.hGlobal)
    finally:
        ole32.ReleaseStgMedium(ctypes.byref(medium))


# ---- ドロップ先（IDropTarget） -------------------------------------------------------
class DropTarget:
    """IDropTarget を ctypes で作ったもの。出来事は events（キュー）に入れる：
    ("enter", パス), ("leave", None), ("drop", パス)。"""

    def __init__(self, hwnd, events, shell32):
        self.hwnd = hwnd
        self.events = events
        self.shell32 = shell32
        self._effect = DROPEFFECT_NONE
        self._helper = self._make_helper()
        self._iids = (_GUID.parse(IID_IUNKNOWN), _GUID.parse(IID_IDROPTARGET))

        hresult, ulong, dword = ctypes.c_long, ctypes.c_ulong, ctypes.c_uint32
        pvoid, pdword = ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint32)
        # POINTL（x, y の 2 つの LONG）は値で渡される。64 ビットでは 8 バイトの整数 1 つと同じ
        point = (ctypes.c_uint64,) if ctypes.sizeof(ctypes.c_void_p) == 8 else (
            ctypes.c_long, ctypes.c_long)
        protos = [
            (ctypes.WINFUNCTYPE(hresult, pvoid, pvoid, ctypes.POINTER(pvoid)), self._query),
            (ctypes.WINFUNCTYPE(ulong, pvoid), lambda _this: 1),   # AddRef
            (ctypes.WINFUNCTYPE(ulong, pvoid), lambda _this: 1),   # Release
            (ctypes.WINFUNCTYPE(hresult, pvoid, pvoid, dword, *point, pdword), self._enter),
            (ctypes.WINFUNCTYPE(hresult, pvoid, dword, *point, pdword), self._over),
            (ctypes.WINFUNCTYPE(hresult, pvoid), self._leave),
            (ctypes.WINFUNCTYPE(hresult, pvoid, pvoid, dword, *point, pdword), self._drop),
        ]
        self._callbacks = [proto(self._safe(fn)) for proto, fn in protos]
        self._vtbl = (ctypes.c_void_p * len(self._callbacks))(
            *[ctypes.cast(cb, ctypes.c_void_p) for cb in self._callbacks])
        self._obj = (ctypes.c_void_p * 1)(ctypes.cast(self._vtbl, ctypes.c_void_p))
        self.pointer = ctypes.cast(self._obj, ctypes.c_void_p)

    @staticmethod
    def _safe(fn):
        """COM から呼ばれる処理で例外を外へ出さない（出すと Python ごと落ちる）。"""
        def wrapper(*args):
            try:
                result = fn(*args)
                return S_OK if result is None else result
            except Exception:
                return S_OK
        return wrapper

    @staticmethod
    def _point(args):
        """値で渡された POINTL を (x, y) に戻す。"""
        if len(args) == 1:
            raw = args[0]
            x, y = raw & 0xFFFFFFFF, raw >> 32
            return (x - (1 << 32) if x >= 1 << 31 else x, y - (1 << 32) if y >= 1 << 31 else y)
        return args[0], args[1]

    def _make_helper(self):
        """ドラッグの絵を描く IDropTargetHelper（作れなければ None）。"""
        try:
            ole32 = ctypes.WinDLL("ole32")
            helper = ctypes.c_void_p()
            clsid, iid = _GUID.parse(CLSID_DRAGDROPHELPER), _GUID.parse(IID_IDROPTARGETHELPER)
            if ole32.CoCreateInstance(ctypes.byref(clsid), None, 1, ctypes.byref(iid),
                                      ctypes.byref(helper)) != S_OK or not helper:
                return None
            return helper.value
        except OSError:
            return None

    def _helper_call(self, index, *args):
        if self._helper:
            types = {3: (ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint32),
                     4: (), 5: (ctypes.c_void_p, ctypes.c_uint32),
                     6: (ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint32)}[index]
            _vtable_call(self._helper, index, ctypes.c_long, *types)(*args)

    def _choose(self, allowed):
        """落とせるときの効果。元のアプリが許す中から、コピー → リンクの順で選ぶ。"""
        if self._effect == DROPEFFECT_NONE:
            return DROPEFFECT_NONE
        for effect in (DROPEFFECT_COPY, DROPEFFECT_LINK):
            if allowed & effect:
                return effect
        return DROPEFFECT_NONE

    # IUnknown
    def _query(self, this, riid, ppv):
        iid = ctypes.cast(riid, ctypes.POINTER(_GUID)).contents
        if iid in self._iids:
            ppv[0] = this
            return S_OK
        ppv[0] = None
        return ctypes.c_long(E_NOINTERFACE).value

    # IDropTarget
    def _enter(self, _this, data_object, _keys, *rest):
        *point, effect = rest
        paths = data_object_files(data_object, self.shell32)
        self._effect = DROPEFFECT_COPY if accepts(paths) else DROPEFFECT_NONE
        effect[0] = self._choose(effect[0])
        pt = _POINT(*self._point(point))
        self._helper_call(3, self.hwnd, data_object, ctypes.byref(pt), effect[0])
        self.events.put(("enter", paths))

    def _over(self, _this, _keys, *rest):
        *point, effect = rest
        effect[0] = self._choose(effect[0])
        pt = _POINT(*self._point(point))
        self._helper_call(5, ctypes.byref(pt), effect[0])

    def _leave(self, _this):
        self._helper_call(4)
        self.events.put(("leave", None))

    def _drop(self, _this, data_object, _keys, *rest):
        *point, effect = rest
        paths = data_object_files(data_object, self.shell32)
        effect[0] = self._choose(effect[0])
        pt = _POINT(*self._point(point))
        self._helper_call(6, data_object, ctypes.byref(pt), effect[0])
        self.events.put(("drop", paths))


class FileDrop:
    """ウィンドウでドロップを受け取れるようにした結果。hwnd：受け取るウィンドウ。
    ole：ドラッグ中の表示もできる（OLE のドロップ先を登録できた）か。"""

    def __init__(self, hwnd, ole, target=None):
        self.hwnd, self.ole, self.target = hwnd, ole, target


def enable_file_drop(root, on_drop, on_drag=None):
    """root（Tk のウィンドウ）へのファイルのドロップで on_drop(パスのリスト) を呼ぶ。
    on_drag(パスのリスト) はドラッグがウィンドウに入ったとき、on_drag(None) は出たとき
    （落とされたときも、on_drop の前に on_drag(None) を呼ぶ）。
    受け取れるようにできたら FileDrop、できなければ None を返す。"""
    if sys.platform != "win32":
        return None
    try:
        user32, shell32, wndproc, set_long, call_proc = _api()
        root.update_idletasks()
        # 枠を含めた一番外側のウィンドウ。中の部品の上に落としても、ここまで届く
        hwnd = int(root.wm_frame(), 16)
    except (OSError, AttributeError, ValueError):
        return None

    events = queue.SimpleQueue()

    # WM_DROPFILES の受け取り（OLE を使えないときのため。送られてきたら OLE のときも受け取る）
    old_proc = [None]

    def proc(h, msg, wparam, lparam):
        if msg == WM_DROPFILES:
            try:
                events.put(("drop", dropped_files(shell32, wparam)))
            except Exception:
                pass
            finally:
                shell32.DragFinish(wparam)
            return 0  # ここでは tkinter を呼ばない（上の説明）
        return call_proc(old_proc[0], h, msg, wparam, lparam)

    callback = wndproc(proc)
    ctypes.set_last_error(0)
    previous = set_long(hwnd, GWLP_WNDPROC, ctypes.cast(callback, ctypes.c_void_p))
    if not previous:
        return None
    old_proc[0] = previous
    _keep.append((callback, previous))

    # OLE のドロップ先（ドラッグ中の表示）。登録できなければ WM_DROPFILES だけで受け取る
    target = None
    try:
        ole32 = ctypes.WinDLL("ole32")
        ole32.OleInitialize(None)  # すでに初期化済みでも害はない
        target = DropTarget(hwnd, events, shell32)
        ole32.RegisterDragDrop.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        if ole32.RegisterDragDrop(hwnd, target.pointer) != S_OK:
            target = None
        else:
            _keep.append(target)
            ole32.RevokeDragDrop.argtypes = [ctypes.c_void_p]
    except OSError:
        target = None
    if target is None:
        shell32.DragAcceptFiles(hwnd, True)

    pending = [None]  # 予約中の poll（ウィンドウを閉じるときに取り消す）

    def poll():
        try:  # 先に次を予約する（呼んだ先で失敗しても受け取りを続けるため）
            pending[0] = root.after(POLL_MS, poll)
        except Exception:  # ウィンドウを閉じた後
            return
        try:
            while True:
                kind, paths = events.get_nowait()
                if kind == "enter":
                    if on_drag is not None:
                        on_drag(paths)
                elif kind == "leave":
                    if on_drag is not None:
                        on_drag(None)
                elif kind == "drop":
                    if on_drag is not None:
                        on_drag(None)
                    if paths:
                        on_drop(paths)
        except queue.Empty:
            pass

    def on_destroy(event):
        """閉じるときに poll の予約を取り消し、OLE のドロップ先の登録を外す
        （残すと、閉じた後に消えた処理を呼ぼうとしてエラーになる）。"""
        if event.widget is not root:
            return
        if pending[0] is not None:
            try:
                root.after_cancel(pending[0])
            except Exception:
                pass
            pending[0] = None
        if target is not None:
            ctypes.WinDLL("ole32").RevokeDragDrop(hwnd)

    root.bind("<Destroy>", on_destroy, add="+")
    pending[0] = root.after(POLL_MS, poll)
    return FileDrop(hwnd, target is not None, target)
