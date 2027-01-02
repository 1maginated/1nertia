"""The Win32 window calls that docking needs. Windows only.

Every function is declared with its types: without them ctypes cuts window
handles to 32 bits.
"""
import ctypes
from ctypes import wintypes as w

HWND_TOPMOST, HWND_NOTOPMOST = -1, -2
_NOSIZE, _NOMOVE, _NOACTIVATE, _FRAMECHANGED, _ASYNC = 0x1, 0x2, 0x10, 0x20, 0x4000
_GWL_EXSTYLE, _WS_EX_TOPMOST = -20, 0x8
_GW_HWNDPREV, _GA_ROOT = 3, 2
_DWMWA_NO_TRANSITIONS, _DWMWA_CORNERS, _DWMWA_BORDER = 3, 33, 34

_user32 = ctypes.WinDLL("user32", use_last_error=True)
_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_dwmapi = ctypes.WinDLL("dwmapi")

_EnumProc = ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
_EventProc = ctypes.WINFUNCTYPE(None, w.HANDLE, w.DWORD, w.HWND, w.LONG, w.LONG, w.DWORD, w.DWORD)


class Placement(ctypes.Structure):
    _fields_ = [("length", w.UINT), ("flags", w.UINT), ("show", w.UINT),
                ("min", w.POINT), ("max", w.POINT), ("normal", w.RECT)]


def _declare(dll, name, result, *args):
    f = getattr(dll, name)
    f.restype, f.argtypes = result, args
    return f


_EnumWindows = _declare(_user32, "EnumWindows", w.BOOL, _EnumProc, w.LPARAM)
_IsWindow = _declare(_user32, "IsWindow", w.BOOL, w.HWND)
_IsIconic = _declare(_user32, "IsIconic", w.BOOL, w.HWND)
_IsWindowVisible = _declare(_user32, "IsWindowVisible", w.BOOL, w.HWND)
_GetWindowRect = _declare(_user32, "GetWindowRect", w.BOOL, w.HWND, ctypes.POINTER(w.RECT))
_GetWindow = _declare(_user32, "GetWindow", w.HWND, w.HWND, w.UINT)
_GetAncestor = _declare(_user32, "GetAncestor", w.HWND, w.HWND, w.UINT)
_WindowFromPoint = _declare(_user32, "WindowFromPoint", w.HWND, w.POINT)
_GetCursorPos = _declare(_user32, "GetCursorPos", w.BOOL, ctypes.POINTER(w.POINT))
_GetForegroundWindow = _declare(_user32, "GetForegroundWindow", w.HWND)
_SetForegroundWindow = _declare(_user32, "SetForegroundWindow", w.BOOL, w.HWND)
_GetAsyncKeyState = _declare(_user32, "GetAsyncKeyState", ctypes.c_short, ctypes.c_int)
_GetSystemMetrics = _declare(_user32, "GetSystemMetrics", ctypes.c_int, ctypes.c_int)
_GetWindowLong = _declare(_user32, "GetWindowLongW", w.LONG, w.HWND, ctypes.c_int)
_GetWindowPid = _declare(_user32, "GetWindowThreadProcessId", w.DWORD, w.HWND, ctypes.POINTER(w.DWORD))
_SetWindowPos = _declare(_user32, "SetWindowPos", w.BOOL, w.HWND, w.HWND, *[ctypes.c_int] * 4, w.UINT)
_GetPlacement = _declare(_user32, "GetWindowPlacement", w.BOOL, w.HWND, ctypes.POINTER(Placement))
_SetPlacement = _declare(_user32, "SetWindowPlacement", w.BOOL, w.HWND, ctypes.POINTER(Placement))
_SetWinEventHook = _declare(_user32, "SetWinEventHook", w.HANDLE, w.UINT, w.UINT, w.HMODULE, _EventProc,
                            w.DWORD, w.DWORD, w.UINT)
_UnhookWinEvent = _declare(_user32, "UnhookWinEvent", w.BOOL, w.HANDLE)
_OpenProcess = _declare(_kernel32, "OpenProcess", w.HANDLE, w.DWORD, w.BOOL, w.DWORD)
_CloseHandle = _declare(_kernel32, "CloseHandle", w.BOOL, w.HANDLE)
_ImageName = _declare(_kernel32, "QueryFullProcessImageNameW", w.BOOL, w.HANDLE, w.DWORD, w.LPWSTR,
                      ctypes.POINTER(w.DWORD))
_GetAttribute = _declare(_dwmapi, "DwmGetWindowAttribute", w.LONG, w.HWND, w.DWORD, ctypes.c_void_p, w.DWORD)
_SetAttribute = _declare(_dwmapi, "DwmSetWindowAttribute", w.LONG, w.HWND, w.DWORD, ctypes.c_void_p, w.DWORD)


def use_physical_pixels():
    """Per-monitor DPI awareness, so that places are right on every screen."""
    try:
        set_context = _declare(_user32, "SetProcessDpiAwarenessContext", w.BOOL, w.HANDLE)
        if set_context(w.HANDLE(-4)):
            return
    except AttributeError:
        pass
    _user32.SetProcessDPIAware()


def visible_windows():
    found = []

    def add(hwnd, _):
        if _IsWindowVisible(hwnd):
            found.append(hwnd)
        return True

    _EnumWindows(_EnumProc(add), 0)
    return found


def pid_of(hwnd):
    pid = w.DWORD()
    _GetWindowPid(hwnd, ctypes.byref(pid))
    return pid.value


def exe_of(hwnd):
    process = _OpenProcess(0x1000, False, pid_of(hwnd))          # only to read its name
    if not process:
        return ""
    try:
        name, size = ctypes.create_unicode_buffer(1024), w.DWORD(1024)
        return name.value if _ImageName(process, 0, name, ctypes.byref(size)) else ""
    finally:
        _CloseHandle(process)


def exists(hwnd):
    return bool(_IsWindow(hwnd))


def is_minimized(hwnd):
    return bool(_IsIconic(hwnd))


def rect_of(hwnd):
    r = w.RECT()
    _GetWindowRect(hwnd, ctypes.byref(r))
    return r.left, r.top, r.right - r.left, r.bottom - r.top


def foreground():
    return _GetForegroundWindow()


def activate(hwnd):
    return bool(_SetForegroundWindow(hwnd))


def mouse_down():
    button = 2 if _GetSystemMetrics(23) else 1                    # left and right may be swapped
    return bool(_GetAsyncKeyState(button) & 0x8000)


def window_under_mouse():
    point = w.POINT()
    _GetCursorPos(ctypes.byref(point))
    return _GetAncestor(_WindowFromPoint(point), _GA_ROOT)


def is_topmost(hwnd):
    return bool(_GetWindowLong(hwnd, _GWL_EXSTYLE) & _WS_EX_TOPMOST)


def place(hwnd, rect, frame_changed=False):
    return bool(_SetWindowPos(hwnd, None, *rect, 0x4 | _NOACTIVATE | (_FRAMECHANGED if frame_changed else 0)))


def set_topmost(hwnd, on):
    _SetWindowPos(hwnd, HWND_TOPMOST if on else HWND_NOTOPMOST, 0, 0, 0, 0, _NOSIZE | _NOMOVE | _NOACTIVATE)


def raise_quietly(hwnd):
    """Our window to the front of the ordinary ones, without the keyboard focus.
    Windows ignores a plain HWND_TOP from a program that isn't in front."""
    set_topmost(hwnd, True)
    set_topmost(hwnd, False)


def bring_along(other, hwnd):
    """`hwnd` is ours and in front. Bring `other` right behind it, and leave ours topmost."""
    if not is_just_above(hwnd, other):
        set_topmost(hwnd, False)
        _SetWindowPos(other, hwnd, 0, 0, 0, 0, _NOSIZE | _NOMOVE | _NOACTIVATE | _ASYNC)
    set_topmost(hwnd, True)


def put_just_above(hwnd, other):
    """Directly in front of `other`: whatever covers that window covers this one
    too, its own menus and dialogs included."""
    above = _GetWindow(other, _GW_HWNDPREV)
    if above == hwnd:
        if is_topmost(hwnd):
            set_topmost(hwnd, False)
    elif not above or is_topmost(above):
        raise_quietly(hwnd)
    else:
        _SetWindowPos(hwnd, above, 0, 0, 0, 0, _NOSIZE | _NOMOVE | _NOACTIVATE)


def is_just_above(hwnd, other):
    return _GetWindow(other, _GW_HWNDPREV) == hwnd


def popups_over(hwnd, main, pid):
    """Whether `main`'s program shows a menu, a dialog or the like over our window.
    Those that are topmost come in front of it by themselves."""
    x, y, width, height = rect_of(hwnd)
    for other in visible_windows():
        if other == main or pid_of(other) != pid or is_topmost(other) or is_minimized(other):
            continue
        ox, oy, owidth, oheight = rect_of(other)
        if ox < x + width and x < ox + owidth and oy < y + height and y < oy + oheight:
            cloaked = w.DWORD()
            _GetAttribute(other, 14, ctypes.byref(cloaked), ctypes.sizeof(cloaked))
            if not cloaked.value:
                return True
    return False


def placement(hwnd):
    p = Placement(length=ctypes.sizeof(Placement))
    _GetPlacement(hwnd, ctypes.byref(p))
    return p


def set_placement(hwnd, p):
    _SetPlacement(hwnd, ctypes.byref(p))


def square_edges(hwnd, on):
    """Windows 11 rounds the corners and draws a line around every window, and
    fades it in and out. A panel has none of that."""
    for attribute, value in ((_DWMWA_CORNERS, 1 if on else 0),
                             (_DWMWA_BORDER, 0xFFFFFFFE if on else 0xFFFFFFFF),
                             (_DWMWA_NO_TRANSITIONS, 1 if on else 0)):
        data = w.DWORD(value)
        _SetAttribute(hwnd, attribute, ctypes.byref(data), ctypes.sizeof(data))


class OrderWatch:
    """Calls `callback()` on this thread when another window comes to the front,
    and when a window of the program `pid` appears or goes away."""

    def __init__(self, callback, pid):
        def on_event(hook, event, hwnd, kind, child, thread, when):
            if hwnd and kind == 0 and (event == 3 or _GetAncestor(hwnd, _GA_ROOT) == hwnd):
                callback()
        self._proc = _EventProc(on_event)
        self._hooks = [_SetWinEventHook(3, 3, None, self._proc, 0, 0, 0),                # EVENT_SYSTEM_FOREGROUND
                       _SetWinEventHook(0x8002, 0x8003, None, self._proc, pid, 0, 0)]    # EVENT_OBJECT_SHOW, _HIDE

    def close(self):
        hooks, self._hooks = self._hooks, []
        for hook in hooks:
            if hook:
                _UnhookWinEvent(hook)
