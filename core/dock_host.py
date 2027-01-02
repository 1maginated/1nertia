"""The process that follows one of Resolve's Fusion side panels.

Resolve has no way to add a panel of our own to its window. So 1nertia opens
one that is already there, Metadata or the Media Pool, and keeps its own window
exactly on top of it. This module finds the panel and reports where it is;
ui/docking.py moves the window.

It is a process of its own because UI Automation waits for Resolve: while
Resolve is busy, only this process stands still.

The method and the names of Resolve's controls come from FusionDock.cs in
Fusion Arcade, copyright (c) 2027 yealucky, MIT licence, see
licenses/Fusion-Arcade-MIT.txt.

    main.py --dock-host right        follow Metadata ("left" is the Media Pool)
    main.py --dock-host report FILE  write down the names of Resolve's panels

Output: one JSON object per line. It ends when its stdin closes, and then
closes the panel if it was the one that opened it.
"""
import json
import os
import threading
import time

DOCK_FLAG = "--dock-host"

PANELS = {                       # side: (toolbar button, panel)
    "left":  ("btnFusionToggleMediaPool", "Fusion::MediaPoolView"),
    "right": ("btnFusionToggleMetadata",  "Fusion::MetadataView"),
}
MAIN_WINDOW, FUSION_PAGE = "UiMainWindowImp", "UiFusionPanelImp"
BUTTON, SPLITTER = "UiIconTextButton", "Fusion::MultiSplitter"

OPENING_S = 2.0                  # the panel has this long to appear
LOST_S = 10.0                    # give up when Fusion's page is gone for this long
IDLE_S, LOOK_S = .03, .2         # cheap checks, and questions to Resolve
MOVING_S, SETTLE_S = .012, .4    # while a divider or the window is being dragged
GONE_S = {"page": .05, "panel": .15, "closed": .15}      # shorter than that is a layout pass


class Ended(Exception):
    """Docking is over; the text says why."""


class Panel:
    """The side panel, seen through UI Automation."""

    def __init__(self, uia, hwnd, side):
        from core.win_uia import CLASS_NAME
        self._named = lambda name: uia.condition(CLASS_NAME, name)
        self._uia, self._hwnd = uia, hwnd
        self._button_name, self._panel_name = PANELS[side]
        self.page = self.button = self.slot = None

    def find(self):
        """Look up Fusion's page and the button: "open", "away" when another page
        is showing, "gone" without a Fusion page, or "no-button"."""
        self.page = self.button = self.slot = None
        page = self._uia.window(self._hwnd).first(self._named(FUSION_PAGE))
        if page is None:
            return "gone"
        if page.offscreen:
            return "away"
        self.page = page
        for item in page.all(self._named(BUTTON)):
            if "." + self._button_name in item.automation_id and item.enabled and not item.offscreen:
                self.button = item
                return "open"
        return "no-button"

    def find_slot(self):
        splitter = self.page.first(self._named(SPLITTER))
        slot = splitter.first(self._named(self._panel_name)) if splitter else None
        if slot is None or slot.offscreen or min(slot.rect[2:]) < 1:
            return False
        self.slot = slot
        return True

    def where(self):
        """(place, ""), or (None, what is missing)."""
        if self.page.offscreen:
            return None, "page"
        if not self.button.checked:
            return None, "closed"
        rect = self.slot.rect
        if self.slot.offscreen or min(rect[2:]) < 1:
            return None, "panel"
        return rect, ""


def _find_resolve(uia, win):
    from core.win_uia import UiaError
    wanted = os.environ.get("INERTIA_DOCK_EXE", "Resolve.exe").lower()
    for hwnd in win.visible_windows():
        if os.path.basename(win.exe_of(hwnd)).lower() != wanted:
            continue
        try:
            if uia.window(hwnd).class_name == MAIN_WINDOW:
                return hwnd
        except UiaError:
            pass
    return None


def follow(side, send, stop):
    from core import win_windows as win
    from core.win_uia import Automation, UiaError
    win.use_physical_pixels()
    uia = Automation()
    hwnd = _find_resolve(uia, win)
    if hwnd is None:
        raise Ended("no-resolve")
    panel, opened = Panel(uia, hwnd, side), False
    try:
        found = "away" if win.is_minimized(hwnd) else panel.find()
        if found != "open":
            raise Ended("no-panel" if found == "no-button" else "no-fusion")
        if not panel.button.checked:
            if stop.is_set():
                return
            panel.button.press()
            opened = True
        end = time.monotonic() + OPENING_S
        while not (panel.button.checked and panel.find_slot()):
            if stop.wait(.05):
                return
            if time.monotonic() > end:
                raise Ended("no-panel")
        _track(panel, hwnd, win, send, stop)
    finally:
        # A panel that was open before belongs to the user's layout
        try:
            if opened and panel.button and panel.button.enabled and panel.button.checked:
                panel.button.press()
        except UiaError:
            pass


def _track(panel, hwnd, win, send, stop):
    from core.win_uia import UiaError
    last, frame, looked, moving_until, lost, gone = None, None, 0.0, 0.0, None, None
    while True:
        now = time.monotonic()
        if not win.exists(hwnd):
            raise Ended("resolve-closed")
        now_frame = win.rect_of(hwnd)
        if now_frame != frame or (win.mouse_down() and win.foreground() == hwnd):
            moving_until = now + SETTLE_S
        frame = now_frame
        moving = now < moving_until
        if moving or now - looked >= LOOK_S:
            looked = now
            try:
                rect, missing = None, ""
                if win.is_minimized(hwnd):
                    pass
                elif lost is not None:
                    found = panel.find()
                    if found == "open" and panel.button.checked and panel.find_slot():
                        (rect, missing), lost = panel.where(), None
                    elif found == "away":
                        lost = now
                    elif now - lost > LOST_S:
                        raise Ended("lost")
                else:
                    rect, missing = panel.where()
                if missing:
                    gone = gone if gone is not None else now
                    waiting = now - gone < GONE_S[missing]
                    if missing == "closed" and not waiting:
                        raise Ended("closed")
                else:
                    gone, waiting = None, False
                if waiting:                      # ask again right away, and stay put meanwhile
                    message, moving_until = last, now + SETTLE_S
                else:
                    message = {"state": "hidden"} if rect is None else {"state": "shown", "rect": list(rect)}
            except UiaError as e:
                if e.busy:                       # Resolve is working: stay where we are
                    message = last
                else:                            # Resolve rebuilt its page, look again
                    message, lost = {"state": "hidden"}, lost if lost is not None else now
                    moving_until = 0.0
            if message is not None and message != last:
                send(dict(message, hwnd=hwnd))
                last = message
        if lost is not None:
            pause = .5
        else:
            pause = MOVING_S if moving else IDLE_S
        if stop.wait(pause):
            return


def report(path):
    """Every panel and button of Resolve's window with its place, for finding
    the names in another version or page. Leaves out the texts on screen."""
    from core import win_windows as win
    from core.win_uia import Automation, UiaError
    win.use_physical_pixels()
    uia = Automation()
    hwnd = _find_resolve(uia, win)
    if hwnd is None:
        raise Ended("no-resolve")
    seen = {}
    for item in uia.window(hwnd).all(uia.everything()):
        try:
            if item.offscreen:
                continue
            key = (item.class_name, item.automation_id.rsplit(".", 1)[-1])
            seen.setdefault(key, []).append(item.rect)
        except UiaError:
            pass
    with open(path, "w", encoding="utf-8") as f:
        for (cls, name), rects in sorted(seen.items()):
            f.write(f"{cls}\t{name}\t{len(rects)}x\t{rects[0]}\n")


def main(args):
    # Not sys.stdin and sys.stdout: pythonw.exe, which Resolve starts us with, may not have them
    pipe_in, out = os.fdopen(os.dup(0), "rb"), os.fdopen(os.dup(1), "wb")

    def send(message):
        out.write(json.dumps(message).encode() + b"\n")
        out.flush()

    stop = threading.Event()

    def wait_for_end():
        try:
            pipe_in.read()
        except Exception:
            pass
        stop.set()

    code = 0
    try:
        if args[:1] == ["report"]:
            report(args[1])
        else:
            threading.Thread(target=wait_for_end, daemon=True).start()
            follow(args[0], send, stop)
        why = ""
    except Ended as e:
        why = str(e)
    except Exception as e:                       # the pipe is gone, or UI Automation failed
        why, code = f"error: {e}", 1
    try:
        send({"state": "ended", "why": why})
    except OSError:
        pass
    # A call into a Resolve that hangs must not keep this process alive
    os._exit(code)
