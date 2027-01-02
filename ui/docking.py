"""Puts 1nertia's window in the place of one of Resolve's Fusion side panels.

core/dock_host.py finds the panel and reports where it is. This is the other
half: it takes the frame off our window, keeps it on top of the panel, and puts
everything back on undock. If any of it fails, 1nertia is the normal window.

The window stays the same one throughout. It never becomes a child of Resolve's
or owned by it: Windows would then share one input queue between the two
programs, and when one hangs the other would too.
"""
import json
import logging
import subprocess
import sys
import threading

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtWidgets import QApplication

from core.dock_host import DOCK_FLAG
from core.fusion_client import _MAIN_PY
from core.platform_config import win_subprocess_kwargs

log = logging.getLogger("mflow")

SIDES = ("left", "right")
SMALLEST = (160, 90)             # smaller panels are as good as closed
ANSWER_MS = 15000                # for finding Resolve's panel in a big project
ORDER_MS = 50                    # how often to look whether we are still in front of Resolve

_WHY = {
    "no-resolve": "Open DaVinci Resolve first, then dock",
    "no-fusion":  "Open the Fusion page in Resolve first, then dock",
    "no-panel":   "Resolve didn't show that panel. Open it on the Fusion page and try again",
}


def _host_command(side):
    if getattr(sys, "frozen", False):
        return [sys.executable, DOCK_FLAG, side]
    return [sys.executable, _MAIN_PY, DOCK_FLAG, side]


class _Session:
    def __init__(self, side, quiet):
        self.side, self.quiet = side, quiet
        self.ready = self.stopping = self.failed = False
        self.proc, self.why = None, ""


class Docking(QObject):
    changed = Signal(str, str)           # "left", "right", "pending" or "" (floating), message
    _said = Signal(object, object)       # from the reader thread: session, message (None at the end)

    def __init__(self, window, win32=None, command=_host_command):
        super().__init__(window)
        if win32 is None and sys.platform == "win32":
            from core import win_windows as win32
        self._w, self._win, self._command = window, win32, command
        self._session = None
        self._next = None                # side to move to once this session has ended
        self._floating = None            # how the window was before docking
        self._rect = self._resolve = self._watch = None
        self._closing = False
        self.topmost = False             # the user's "Always on top", for when we float
        self._said.connect(self._on_message)
        self._order = QTimer(self, interval=ORDER_MS)
        self._order.timeout.connect(self._keep_order)
        self._check = QTimer(self, singleShot=True, interval=60)
        self._check.timeout.connect(self._check_place)

    @property
    def available(self):
        return self._win is not None

    @property
    def side(self):
        """Where we are docked, or ''."""
        return self._session.side if self._floating is not None and self._session else ""

    @property
    def holds_window(self):
        return self._floating is not None

    # ── Start and stop ────────────────────────────────────────────────────────

    def dock(self, side, quiet=False):
        """`quiet` is for docking by ourselves at startup: no message if it fails."""
        if not self.available or self._closing or side not in SIDES:
            return
        if self._session:
            if self._session.side != side or self._session.stopping:
                self._next = side
                self._stop()
            return
        session = self._session = _Session(side, quiet)
        self.changed.emit("pending", "")
        try:
            session.proc = subprocess.Popen(
                self._command(side), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL, **win_subprocess_kwargs())
        except OSError as e:
            log.warning("[Dock] Could not start: %s", e)
            QTimer.singleShot(0, lambda: self._on_message(session, None))
            return
        threading.Thread(target=self._read, args=(session,), daemon=True).start()
        QTimer.singleShot(ANSWER_MS, lambda: session.ready or self._session is not session or self._give_up())

    def undock(self):
        self._next = None
        self._stop()

    def close(self):
        """1nertia is closing. The host closes Resolve's panel on its own."""
        self._closing = True
        QApplication.setQuitOnLastWindowClosed(True)           # _show_at switched it off
        self._unwatch()
        self._stop()

    def _stop(self):
        if self._session and not self._session.stopping:
            self._session.stopping = True
            self._check.stop()
            try:
                self._session.proc.stdin.close()
            except (AttributeError, OSError):
                pass
            session = self._session
            if not self._closing:
                QTimer.singleShot(3000, lambda: self._session is session and session.proc and session.proc.kill())

    def _give_up(self):
        log.warning("[Dock] No answer from Resolve in %d s", ANSWER_MS // 1000)
        self._session.failed = True
        self._stop()

    def _read(self, session):
        try:
            for line in session.proc.stdout:
                self._said.emit(session, json.loads(line))
            session.proc.wait()
            session.proc.stdout.close()
        except (OSError, ValueError, RuntimeError):
            pass
        try:
            self._said.emit(session, None)
        except RuntimeError:             # 1nertia has closed meanwhile
            pass

    def _on_message(self, session, message):
        if self._closing or session is not self._session:
            return
        if message is None:
            self._ended(session)
        elif message["state"] == "ended":
            session.why = message["why"]
        elif session.stopping:
            return
        elif message["state"] == "shown" and message["rect"][2] >= SMALLEST[0] and message["rect"][3] >= SMALLEST[1]:
            self._resolve = message["hwnd"]
            try:
                self._show_at(tuple(message["rect"]))
            except Exception as e:
                log.error("[Dock] Could not place the window: %s", e, exc_info=True)
                session.failed = True
                self._stop()
                return
            if not session.ready:
                session.ready = True
                self.changed.emit(session.side, "")
        elif self.holds_window:
            self._w.hide()

    def _ended(self, session):
        log.info("[Dock] Ended: %s", session.why or "undocked")
        self._session = None
        if self._next:
            side, self._next = self._next, None
            self.dock(side)
            return
        self._float()
        text = ""
        if not session.quiet and (session.failed or not (session.ready or session.stopping)):
            text = _WHY.get(session.why, "Docking didn't work, so this stays a normal window. The log says more")
        self.changed.emit("", text)

    # ── The window ────────────────────────────────────────────────────────────

    @property
    def _hwnd(self):
        return int(self._w.winId())

    def _show_at(self, rect):
        first = self._floating is None
        if first:
            self._floating = (self._win.placement(self._hwnd), self._w.minimumSize())
            QApplication.setQuitOnLastWindowClosed(False)      # hidden is not closed
            if self._w.isMaximized() or self._w.isMinimized():
                self._w.showNormal()
            self._w.setMinimumSize(*SMALLEST)
            # On the QWindow this changes the style in place. QWidget.setWindowFlags
            # would make a new window, see Backend._set_always_on_top_native.
            self._w.windowHandle().setFlag(Qt.WindowType.FramelessWindowHint, True)
            self._w.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
            self._win.square_edges(self._hwnd, True)
            self._resolve_pid = self._win.pid_of(self._resolve)
            self._watch = self._win.OrderWatch(self._keep_order, self._resolve_pid)
            self._order.start()
        self._rect = rect
        self._win.place(self._hwnd, rect, frame_changed=first)
        if not self._w.isVisible():
            self._w.show()
            self._win.place(self._hwnd, rect)
        if first:
            self._keep_order()
        self._check.start()

    def _check_place(self):
        """A move to a screen with another scaling makes Windows resize us once more."""
        if self.holds_window and self._w.isVisible() and self._win.rect_of(self._hwnd) != self._rect:
            self._win.place(self._hwnd, self._rect)

    def _float(self):
        if self._floating is None:
            return
        (placement, smallest), self._floating = self._floating, None
        self._unwatch()
        self._check.stop()
        try:
            self._win.square_edges(self._hwnd, False)
            self._w.windowHandle().setFlag(Qt.WindowType.FramelessWindowHint, False)
            self._w.setMinimumSize(smallest)
            self._w.show()
            self._win.set_placement(self._hwnd, placement)
            self._win.raise_quietly(self._hwnd)
            if self.topmost:
                self._win.set_topmost(self._hwnd, True)
        finally:
            self._w.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, False)
            QApplication.setQuitOnLastWindowClosed(True)

    def _unwatch(self):
        self._order.stop()
        if self._watch:
            self._watch.close()
            self._watch = None

    # ── In front of Resolve, behind everything that covers it ─────────────────

    def _keep_order(self):
        """Resolve comes in front of us without being asked to: late after a click,
        and along with every tooltip, because Windows raises a window with the ones
        that belong to it. So while Resolve is used we are above all windows, and
        step back only for its own menus and dialogs."""
        if not self.holds_window or self._closing or not self._w.isVisible():
            return
        win, us, resolve = self._win, self._hwnd, self._resolve
        try:
            front = win.foreground()
            if not front:                # between two windows
                return
            if front == us:
                if not win.is_topmost(us):
                    win.bring_along(resolve, us)
            elif win.pid_of(front) == self._resolve_pid and not win.popups_over(us, resolve, self._resolve_pid):
                if not win.is_topmost(us):
                    win.set_topmost(us, True)
            elif win.is_topmost(us) or not win.is_just_above(us, resolve):
                win.put_just_above(us, resolve)
        except Exception as e:
            log.debug("[Dock] Window order: %s", e)

    def give_focus_back(self):
        """The mouse went from us to Resolve: its shortcuts work again at once,
        as they do with its own panels."""
        if self.side and self._win.foreground() == self._hwnd and not self._win.mouse_down() \
                and self._win.window_under_mouse() == self._resolve:
            self._win.activate(self._resolve)
