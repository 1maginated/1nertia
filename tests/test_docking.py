"""Docking without Windows: what 1nertia does with the answers of the host.
The real windows are in docking_on_windows.py."""
import json, os, subprocess, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_backend as tb
from core.platform_config import settings_file

HOST = """
import json, sys
for message in json.loads(sys.argv[1]):
    print(json.dumps(message), flush=True)
if not any(m["state"] == "ended" for m in json.loads(sys.argv[1])):
    sys.stdin.read()
"""
SHOWN = {"state": "shown", "rect": [700, 90, 371, 500], "hwnd": 7}


class FakeWindows:
    """Stands in for core/win_windows.py."""

    class OrderWatch:
        def __init__(self, callback, pid): pass
        def close(self): pass

    def __init__(self, win):
        self.win, self.top, self.activated, self.popups = win, False, [], False

    def placement(self, hwnd): return self.win.geometry()
    def set_placement(self, hwnd, place): self.win.setGeometry(place)
    def place(self, hwnd, rect, frame_changed=False): self.win.setGeometry(*rect)
    def rect_of(self, hwnd): return self.win.geometry().getRect()
    def foreground(self): return 7
    def pid_of(self, hwnd): return hwnd
    def popups_over(self, hwnd, main, pid): return self.popups
    def is_just_above(self, hwnd, other): return True
    def is_topmost(self, hwnd): return self.top
    def set_topmost(self, hwnd, on): self.top = on
    def mouse_down(self): return False
    def window_under_mouse(self): return 7
    def activate(self, hwnd): self.activated.append(hwnd)
    def square_edges(self, hwnd, on): pass
    def put_just_above(self, hwnd, other): self.top = False
    def raise_quietly(self, hwnd): self.top = False
    def bring_along(self, other, hwnd): self.top = True


CLOSE_DOCKED = """
import json, sys
sys.path.insert(0, %r)
import test_docking as td
from PySide6.QtCore import QTimer
app = td.tb.QApplication([])
win = td.tb.main.MFlowWindow(); win.show()
dock = win._backend._docking
dock._win = td.FakeWindows(win)
dock._command = lambda side: [sys.executable, "-c", td.HOST, json.dumps([td.SHOWN])]
dock.changed.connect(lambda side, text: side == "right" and QTimer.singleShot(100, win.close))
dock.dock("right")
app.exec()
print("left the event loop", flush=True)
td.os._exit(0)
""" % os.path.dirname(os.path.abspath(__file__))


class DockingTest(unittest.TestCase):
    setUpClass = classmethod(tb.BackendTest.__dict__["setUpClass"].__func__)
    tearDownClass = classmethod(tb.BackendTest.__dict__["tearDownClass"].__func__)
    js, wait = tb.BackendTest.js, tb.BackendTest.wait

    def setUp(self):
        self.dock, self.said = self.backend._docking, []
        self.dock._win = self.fake = FakeWindows(self.win)
        self.dock.changed.connect(self.hear)
        self.js("closeWelcome(); $('btn-dock') || _addDockControls();0")
        self.before = self.win.geometry()

    def tearDown(self):
        self.backend.undock()
        self.until(lambda: self.dock._session is None)
        self.dock.changed.disconnect(self.hear)
        self.dock._win = None if sys.platform != "win32" else self.dock._win

    def hear(self, side, text):
        self.said.append((side, text))

    def until(self, condition, seconds=8):
        for _ in range(seconds * 50):
            if condition():
                return
            tb.spin(20)
        raise AssertionError(f"timed out; said {self.said}")

    def answer(self, *messages):
        self.dock._command = lambda side: [sys.executable, "-c", HOST, json.dumps(messages)]

    def saved_side(self):
        with open(settings_file(), encoding="utf-8") as f:
            return json.load(f).get("dock_side", "")

    def test_the_button_docks_over_metadata_and_back(self):
        sides = []
        self.answer(SHOWN)
        command = self.dock._command
        self.dock._command = lambda side: sides.append(side) or command(side)
        self.js("$('btn-dock').click();0")
        self.until(lambda: self.dock.side == "right")
        self.assertEqual(sides, ["right"])
        self.assertEqual(self.win.geometry().getRect(), (700, 90, 371, 500))
        self.wait("document.documentElement.classList.contains('stack') && $('btn-dock').classList.contains('active')")
        self.assertEqual(self.saved_side(), "right")
        self.js("$('btn-dock').click();0")
        self.until(lambda: self.dock._session is None)
        self.assertEqual(self.win.geometry(), self.before)
        self.assertEqual(self.win.minimumSize().width(), 460)
        self.wait("!/docked|tabbed|stack/.test(document.documentElement.className)")
        self.assertEqual(self.saved_side(), "")

    def test_every_control_fits_in_small_panels(self):
        self.answer(SHOWN)
        self.dock.dock("right")
        self.until(lambda: self.dock.side)
        for size in ((371, 198), (240, 600), (300, 760), (480, 300), (620, 380)):
            self.dock._show_at((700, 90, *size))
            self.wait(f"innerWidth==={size[0]} && innerHeight==={size[1]}")
            tb.spin(250)
            for mode in ("easing", "spring"):
                out = self.js(f"setMode({mode!r}); ['btn-dock','btn-apply','btn-aall','curve-canvas','tab-presets','tab-nodes']"
                              ".filter(id=>{const r=$(id).getBoundingClientRect(); return r.width<8 || r.left<-1 || r.top<-1"
                              " || r.right>innerWidth+1 || r.bottom>innerHeight+1}).join()")
                self.assertEqual(out, "", size)

    def test_a_compact_window_is_compact_again_afterwards(self):
        self.js("toggleCompact();0")
        self.wait("compact && innerWidth===460")
        self.answer(SHOWN)
        self.dock.dock("right")
        self.until(lambda: self.dock.side)
        self.wait("!compact && document.documentElement.classList.contains('tabbed')")
        self.backend.undock()
        self.wait("compact")
        self.js("toggleCompact();0")
        self.wait("!compact && innerWidth===940")

    def test_a_failure_says_why_and_leaves_the_window_alone(self):
        for why, text in (("no-fusion", "Fusion page"), ("no-panel", "didn't show"), ("error: x", "normal window")):
            self.answer({"state": "ended", "why": why})
            self.said.clear()
            self.dock.dock("right")
            self.until(lambda: len(self.said) == 2)
            self.assertIn(text, self.said[1][1])
            self.assertEqual(self.win.geometry(), self.before)

    def test_docks_again_at_startup_without_complaining(self):
        self.backend._settings["dock_side"] = "right"
        self.answer({"state": "ended", "why": "no-fusion"})
        self.backend.dock_again()
        self.until(lambda: len(self.said) == 2)
        self.assertEqual(self.said[1], ("", ""))
        self.js("openSettings(); saveSettings();0")
        tb.spin(300)
        self.assertEqual(self.saved_side(), "right", "saving the settings keeps it")

    def test_hidden_is_not_closed(self):
        self.answer(SHOWN, {"state": "hidden", "hwnd": 7})
        self.dock.dock("right")
        self.until(lambda: self.dock.side and not self.win.isVisible())
        tb.spin(300)
        self.backend.undock()
        self.until(lambda: self.win.isVisible() and self.win.geometry() == self.before)

    def test_closing_while_docked_ends_the_program(self):
        try:
            done = subprocess.run([sys.executable, "-c", CLOSE_DOCKED], capture_output=True, text=True,
                                  encoding="utf-8", errors="replace", timeout=25)
        except subprocess.TimeoutExpired:
            self.fail("1nertia kept running without a window")
        self.assertIn("left the event loop", done.stdout, done.stderr[-2000:])

    def test_always_on_top_waits_until_we_float(self):
        self.answer(SHOWN)
        self.dock.dock("right")
        self.until(lambda: self.dock.side)
        self.fake.foreground = lambda: 99                 # another program
        self.until(lambda: not self.fake.top)
        self.backend.set_always_on_top(True)
        tb.spin(200)
        self.assertFalse(self.fake.top)
        self.backend.undock()
        self.until(lambda: self.dock._session is None)
        self.assertTrue(self.fake.top)
        self.backend.set_always_on_top(False)

    def test_steps_back_only_for_what_resolve_shows_over_us(self):
        self.answer(SHOWN)
        self.dock.dock("right")
        self.until(lambda: self.dock.side and self.fake.top)
        self.fake.popups = True
        self.until(lambda: not self.fake.top)
        self.fake.popups = False
        self.until(lambda: self.fake.top)

    def test_the_keyboard_goes_back_to_resolve_only_when_we_had_it(self):
        self.answer(SHOWN)
        self.dock.dock("right")
        self.until(lambda: self.dock.side)
        self.dock.give_focus_back()
        self.assertEqual(self.fake.activated, [])
        self.fake.foreground = lambda: int(self.win.winId())
        self.dock.give_focus_back()
        self.assertEqual(self.fake.activated, [7])


if __name__ == "__main__":
    unittest.main()
