"""Just enough of Windows UI Automation to find and press a button.

Plain ctypes on the COM interfaces of UIAutomationCore, so 1nertia needs no
package for it. Only core/dock_host.py uses this, in its own process.
Method numbers are positions in the interface, from UIAutomationClient.h.
"""
import ctypes
from ctypes import POINTER, byref, c_int, c_long, c_ulong, c_void_p
from ctypes import wintypes

CLASS_NAME, AUTOMATION_ID = 30012, 30011      # property ids
INVOKE, TOGGLE = 10000, 10015                 # pattern ids
DESCENDANTS = 4

_ole32 = ctypes.WinDLL("ole32")
_oleaut32 = ctypes.WinDLL("oleaut32")
_oleaut32.SysAllocString.restype = c_void_p
_oleaut32.SysAllocString.argtypes = [wintypes.LPCWSTR]
_oleaut32.SysFreeString.argtypes = [c_void_p]


class UiaError(OSError):
    def __init__(self, hresult):
        self.hresult = hresult & 0xFFFFFFFF
        super().__init__(f"UI Automation error 0x{self.hresult:08X}")

    @property
    def busy(self):
        """Resolve didn't answer in time. The element itself is still fine."""
        return self.hresult in (0x80131505, 0x8001011F)      # UIA_E_TIMEOUT, RPC_E_TIMEOUT


class _GUID(ctypes.Structure):
    _fields_ = [("a", c_ulong), ("b", ctypes.c_ushort), ("c", ctypes.c_ushort), ("d", ctypes.c_ubyte * 8)]

    def __init__(self, text):
        super().__init__()
        result = _ole32.CLSIDFromString(ctypes.c_wchar_p("{%s}" % text), byref(self))
        if result:
            raise UiaError(result)


class _VARIANT(ctypes.Structure):
    _fields_ = [("vt", ctypes.c_ushort), ("reserved", ctypes.c_ushort * 3), ("value", c_void_p), ("rest", c_void_p)]


class _Com:
    """Owns one reference to a COM object."""

    def __init__(self, pointer):
        if not pointer:
            raise ValueError("null COM pointer")
        self._p = pointer

    def _call(self, number, types, *args):
        table = ctypes.cast(self._p, POINTER(POINTER(c_void_p))).contents
        result = ctypes.WINFUNCTYPE(c_long, c_void_p, *types)(table[number])(self._p, *args)
        if result < 0:
            raise UiaError(result)

    def _get(self, number, kind):
        value = kind()
        self._call(number, [POINTER(kind)], byref(value))
        return value

    def _text(self, number):
        bstr = self._get(number, c_void_p)
        try:
            return ctypes.wstring_at(bstr.value) if bstr.value else ""
        finally:
            _oleaut32.SysFreeString(bstr)

    def __del__(self):
        pointer, self._p = getattr(self, "_p", None), None
        if pointer:
            try:
                table = ctypes.cast(pointer, POINTER(POINTER(c_void_p))).contents
                ctypes.WINFUNCTYPE(c_ulong, c_void_p)(table[2])(pointer)
            except Exception:
                pass


class Automation(_Com):
    def __init__(self):
        _ole32.CoInitializeEx(None, 0)
        pointer = c_void_p()
        result = _ole32.CoCreateInstance(
            byref(_GUID("FF48DBA4-60EF-4201-AA87-54103EEF594E")), None, 1,
            byref(_GUID("30CBE57D-D9D0-452A-AB13-7AC5AC4825EE")), byref(pointer))
        if result < 0:
            raise UiaError(result)
        super().__init__(pointer.value)

    def window(self, hwnd):
        found = c_void_p()
        self._call(6, [wintypes.HWND, POINTER(c_void_p)], hwnd, byref(found))
        return Element(found.value)

    def condition(self, property_id, text):
        value = _VARIANT(vt=8, value=_oleaut32.SysAllocString(text))      # VT_BSTR
        found = c_void_p()
        try:
            self._call(23, [c_int, _VARIANT, POINTER(c_void_p)], property_id, value, byref(found))
        finally:
            _oleaut32.SysFreeString(value.value)
        return _Com(found.value)

    def everything(self):
        found = c_void_p()
        self._call(21, [POINTER(c_void_p)], byref(found))
        return _Com(found.value)


class Element(_Com):
    @property
    def class_name(self):
        return self._text(30)

    @property
    def automation_id(self):
        return self._text(29)

    @property
    def enabled(self):
        return bool(self._get(28, wintypes.BOOL).value)

    @property
    def offscreen(self):
        return bool(self._get(38, wintypes.BOOL).value)

    @property
    def rect(self):
        """(x, y, width, height) in physical pixels."""
        r = self._get(43, wintypes.RECT)
        return r.left, r.top, r.right - r.left, r.bottom - r.top

    def first(self, condition):
        found = c_void_p()
        self._call(5, [c_int, c_void_p, POINTER(c_void_p)], DESCENDANTS, condition._p, byref(found))
        return Element(found.value) if found.value else None

    def all(self, condition):
        found = c_void_p()
        self._call(6, [c_int, c_void_p, POINTER(c_void_p)], DESCENDANTS, condition._p, byref(found))
        if not found.value:
            return
        array = _Com(found.value)
        for index in range(array._get(3, c_int).value):
            item = c_void_p()
            array._call(4, [c_int, POINTER(c_void_p)], index, byref(item))
            if item.value:
                yield Element(item.value)

    def _pattern(self, pattern_id, iid):
        found = c_void_p()
        self._call(14, [c_int, POINTER(_GUID), POINTER(c_void_p)], pattern_id, byref(_GUID(iid)), byref(found))
        if not found.value:
            raise UiaError(0x80040204)                                      # UIA_E_NOTSUPPORTED
        return _Com(found.value)

    @property
    def _toggle(self):
        return self._pattern(TOGGLE, "94CF8058-9B8D-4AB9-8BFD-4CD0A33C8C70")

    def press(self):
        try:
            button = self._pattern(INVOKE, "FB377FBE-8EA6-46D5-9C73-6499642D3059")
        except UiaError as e:
            if e.hresult != 0x80040204:
                raise
            button = self._toggle                  # the same method number
        button._call(3, [])

    @property
    def checked(self):
        return self._toggle._get(4, c_int).value == 1
