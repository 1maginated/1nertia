"""Docking against a stand-in for Resolve's window, with the real Windows calls.

Run it by itself on a Windows desktop: python tests/docking_on_windows.py [folder for pictures]
It is not part of `unittest discover`, whose tests have no real windows.
"""
import json, os, subprocess, sys, tempfile, time, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
PICTURES = sys.argv.pop(1) if len(sys.argv) > 1 and not sys.argv[1].startswith("-") else None
HOME = tempfile.mkdtemp(prefix="1nertia_dock_")
os.environ.update(USERPROFILE=HOME, HOME=HOME, APPDATA=HOME, MFLOW_FAKE_BUSY=os.path.join(HOME, "busy"),
                  INERTIA_DOCK_EXE=os.path.basename(sys.executable))

from core import fusion_client
fusion_client._host_command = lambda: [sys.executable, os.path.join(HERE, "fake_resolve.py")]
import core.resolve_watcher, ui.backend
from core.script_server import ResolveHost
for module in (core.resolve_watcher, ui.backend):
    module.resolve_running = lambda pid=None: True
ui.backend.find_resolve = lambda: ResolveHost(1, "uuid")

import ctypes
from ctypes import wintypes
import main
from core import win_windows as win32
from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication, QWidget


PANEL_COLOR = (0x2f, 0x6f, 0x4f)


def spin(ms):
    loop = QEventLoop(); QTimer.singleShot(ms, loop.quit); loop.exec()


def client_rect(hwnd):
    r, p = wintypes.RECT(), wintypes.POINT()
    ctypes.windll.user32.GetClientRect(wintypes.HWND(hwnd), ctypes.byref(r))
    ctypes.windll.user32.ClientToScreen(wintypes.HWND(hwnd), ctypes.byref(p))
    return p.x, p.y, r.right, r.bottom


class Resolve:
    def __init__(self):
        self.proc = subprocess.Popen([sys.executable, os.path.join(HERE, "fake_resolve_window.py")],
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        self.hwnd = self("state")["hwnd"]

    def __call__(self, command):
        self.proc.stdin.write(command + "\n")
        self.proc.stdin.flush()
        return json.loads(self.proc.stdout.readline())

    def panel(self, side):
        """Where the panel really is, worked out from Resolve's own window."""
        state = self("state")[side]
        x, y, _, _ = client_rect(self.hwnd)
        return (x + state["at"][0], y + state["at"][1], *state["size"]) if state["on"] else None

    def quit(self):
        if self.proc.poll() is None:
            self.proc.kill()
        self.proc.wait()
        self.proc.stdin.close(); self.proc.stdout.close()


class DockingOnWindows(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.win = main.MFlowWindow()
        cls.win.show()
        cls.dock = cls.win._backend._docking
        # As in Resolve, whose menu starts 1nertia with pythonw.exe
        cls.dock._command = lambda side: [sys.executable.replace("python.exe", "pythonw.exe"),
                                          os.path.join(os.path.dirname(HERE), "main.py"), "--dock-host", side]
        cls.hwnd = int(cls.win.winId())
        cls.said = []
        cls.dock.changed.connect(lambda side, text: cls.said.append((side, text)))
        cls.until(cls, lambda: cls.js(cls, "!!window.backend || (typeof backend==='object' && !!backend)"), 30)
        cls.js(cls, "closeWelcome();0")

    @classmethod
    def tearDownClass(cls):
        cls.win.close()

    def setUp(self):
        self.resolve = Resolve()
        self.addCleanup(self.resolve.quit)
        self.said.clear()
        self.before = win32.rect_of(self.hwnd)

    def tearDown(self):
        self.dock.undock()
        self.until(lambda: self.dock._session is None)

    def js(self, code):
        box, loop = [], QEventLoop()
        self.win._view.page().runJavaScript(code, 0, lambda r: (box.append(r), loop.quit()))
        QTimer.singleShot(5000, loop.quit)
        loop.exec()
        return box[0] if box else None

    def until(self, condition, seconds=8):
        start = time.monotonic()
        while time.monotonic() - start < seconds:
            if condition():
                return time.monotonic() - start
            spin(10)
        raise AssertionError(f"timed out; said {getattr(self, 'said', None)}")

    def picture(self, name):
        if PICTURES:
            os.makedirs(PICTURES, exist_ok=True)
            spin(700)
            QGuiApplication.primaryScreen().grabWindow(0).save(os.path.join(PICTURES, name + ".png"))

    def docked_at(self, side):
        return self.win.isVisible() and win32.rect_of(self.hwnd) == self.resolve.panel(side)

    def dock_to(self, side):
        self.dock.dock(side)
        took = self.until(lambda: self.dock.side == side)
        self.until(lambda: self.docked_at(side))
        return took

    def until_closed(self, side):
        """Pressing a button takes Resolve a moment."""
        self.until(lambda: not self.resolve("state")[side]["on"], 2)

    def colors(self, rect):
        """What is on the screen there, as {(r, g, b): share}."""
        spin(700)
        screen = QGuiApplication.primaryScreen()
        ratio = screen.devicePixelRatio()
        image = screen.grabWindow(0, *[round(v / ratio) for v in rect]).toImage()
        found = {}
        for x in range(0, image.width(), 3):
            for y in range(0, image.height(), 3):
                c = image.pixelColor(x, y).getRgb()[:3]
                found[c] = found.get(c, 0) + 1
        return {c: n / sum(found.values()) for c, n in found.items()}

    def test_covers_the_panel_exactly_and_floats_again(self):
        took = self.dock_to("right")
        print(f"docked in {took:.2f} s", file=sys.stderr)
        spin(300)
        rect = win32.rect_of(self.hwnd)
        self.assertEqual(rect, self.resolve.panel("right"))
        self.assertEqual(client_rect(self.hwnd), rect, "no frame is left")
        ratio = self.win.devicePixelRatioF()
        self.assertEqual((round(self.win._view.width() * ratio), round(self.win._view.height() * ratio)), rect[2:])
        self.assertEqual(self.js("document.documentElement.classList.contains('docked')"), True)
        self.picture("1-docked-metadata")
        seen = self.colors(rect)
        self.assertNotIn(PANEL_COLOR, seen, "nothing of Resolve's panel shows")
        self.assertGreater(seen.get((10, 10, 11), 0) + seen.get((16, 16, 17), 0), .4, "1nertia is drawn there")
        self.js("backend.undock();0")
        self.until(lambda: self.dock._session is None)
        self.until(lambda: win32.rect_of(self.hwnd) == self.before)
        self.assertEqual(int(self.win.winId()), self.hwnd, "still the same window")
        self.until_closed("right")
        self.assertNotEqual(client_rect(self.hwnd), self.before, "the frame is back")
        self.assertEqual(self.said, [("pending", ""), ("right", ""), ("", "")])
        self.picture("2-floating-again")

    def test_an_open_panel_stays_open(self):
        self.resolve("toggle left")
        self.dock_to("left")
        self.picture("3-docked-media-pool")
        self.dock.undock()
        self.until(lambda: self.dock._session is None)
        self.assertTrue(self.resolve("state")["left"]["on"])

    def test_follows_the_divider_and_the_window(self):
        self.dock_to("right")
        for command in ("sizes 0 500 500", "move 120 90", "sizes 0 700 230"):
            self.resolve(command)
            took = self.until(lambda: self.docked_at("right"), 3)
            print(f"{command}: caught up in {took * 1000:.0f} ms", file=sys.stderr)

    def test_hides_with_the_page_and_comes_back(self):
        self.dock_to("right")
        self.resolve("page edit")
        self.until(lambda: not self.win.isVisible())
        spin(1500)
        self.assertEqual(self.dock.side, "right", "1nertia doesn't quit while it is hidden")
        self.resolve("page fusion")
        self.until(lambda: self.docked_at("right"))
        self.resolve("minimize")
        self.until(lambda: not self.win.isVisible())
        self.resolve("restore")
        self.until(lambda: self.docked_at("right"))

    def test_switches_sides(self):
        self.dock_to("right")
        self.dock_to("left")
        self.until_closed("right")

    def test_closing_the_panel_in_resolve_floats(self):
        self.dock_to("right")
        self.resolve("toggle right")
        self.until(lambda: self.dock._session is None)
        self.until(lambda: win32.rect_of(self.hwnd) == self.before)
        self.assertFalse(self.resolve("state")["right"]["on"])

    def test_a_busy_resolve_changes_nothing(self):
        self.dock_to("right")
        place = win32.rect_of(self.hwnd)
        self.resolve("busy 4")
        slowest, end = 0, time.monotonic() + 3.5
        while time.monotonic() < end:
            start = time.monotonic(); spin(5)
            slowest = max(slowest, time.monotonic() - start)
        print(f"longest pause of 1nertia while Resolve hangs: {slowest * 1000:.0f} ms", file=sys.stderr)
        self.assertLess(slowest, .5)
        self.assertEqual((self.win.isVisible(), win32.rect_of(self.hwnd)), (True, place))
        self.resolve("sizes 0 500 400")
        self.until(lambda: self.docked_at("right"))

    def test_finds_the_panel_again_after_resolve_rebuilt_its_page(self):
        self.dock_to("right")
        self.resolve("rebuild")
        self.until(lambda: self.docked_at("right"))
        self.assertEqual(self.dock.side, "right")

    def test_floats_when_resolve_closes(self):
        self.dock_to("right")
        self.resolve.quit()
        self.until(lambda: self.dock._session is None)
        self.until(lambda: self.win.isVisible() and win32.rect_of(self.hwnd) == self.before)

    def test_says_what_is_missing(self):
        self.resolve("page edit")
        self.dock.dock("right")
        self.until(lambda: self.said and self.said[-1][1])
        self.assertIn("Fusion page", self.said[-1][1])
        self.assertEqual(win32.rect_of(self.hwnd), self.before)
        self.resolve.quit()
        self.dock.dock("right")
        self.until(lambda: "DaVinci Resolve first" in self.said[-1][1])

    def test_a_maximized_window_comes_back_maximized(self):
        self.win.showMaximized(); spin(500)
        whole = win32.rect_of(self.hwnd)
        try:
            self.dock_to("right")
            self.dock.undock()
            self.until(lambda: self.dock._session is None)
            self.until(lambda: self.win.isMaximized() and win32.rect_of(self.hwnd) == whole)
        finally:
            self.win.showNormal(); spin(300)

    def test_order_of_the_windows(self):
        self.dock_to("right")
        self.resolve("front")
        win32.activate(self.resolve.hwnd)
        self.until(lambda: win32.foreground() == self.resolve.hwnd)
        self.until(lambda: win32.is_just_above(self.hwnd, self.resolve.hwnd))
        self.assertFalse(win32.is_topmost(self.hwnd))
        menu = self.resolve("menu right")["menu"]
        spin(300)
        x, y, *_ = win32.rect_of(menu)
        self.assertEqual(win32._GetAncestor(win32._WindowFromPoint(wintypes.POINT(x + 8, y + 8)), 2), menu,
                         "Resolve's own menus open in front of 1nertia")
        self.picture("4-resolve-menu-in-front")
        self.resolve("nomenu")
        cover = QWidget(); cover.setWindowTitle("Another program")
        cover.setGeometry(0, 0, 1000, 700); cover.show(); cover.activateWindow()
        other = int(cover.winId())
        self.until(lambda: win32.foreground() == other)
        spin(200)
        x, y, w, h = win32.rect_of(self.hwnd)
        middle = wintypes.POINT(x + w // 2, y + h // 2)
        self.assertEqual(win32._GetAncestor(win32._WindowFromPoint(middle), 2), other, "covered together with Resolve")
        self.assertTrue(self.win.isVisible())
        win32.activate(self.hwnd)
        self.until(lambda: win32.foreground() == self.hwnd)
        self.until(lambda: win32.is_topmost(self.hwnd))
        viewer = wintypes.POINT(client_rect(self.resolve.hwnd)[0] + 200, y + h // 2)
        self.until(lambda: win32._GetAncestor(win32._WindowFromPoint(viewer), 2) == self.resolve.hwnd)
        win32.activate(other)
        self.until(lambda: win32.foreground() == other)
        win32.activate(self.resolve.hwnd)
        self.until(lambda: win32.foreground() == self.resolve.hwnd)
        self.until(lambda: win32.is_just_above(self.hwnd, self.resolve.hwnd))
        self.assertEqual(win32._GetAncestor(win32._WindowFromPoint(middle), 2), self.hwnd)
        cover.close()

    def covered(self, ms):
        """For how much of that time 1nertia can't be seen in its place, in ms."""
        x, y, w, h = win32.rect_of(self.hwnd)
        middle, lost = wintypes.POINT(x + w // 2, y + h // 2), 0
        last, end = time.monotonic(), time.monotonic() + ms / 1000
        while last < end:
            spin(3)
            now = time.monotonic()
            if win32._GetAncestor(win32._WindowFromPoint(middle), 2) != self.hwnd:
                lost += (now - last) * 1000
            last = now
        return round(lost)

    def resolve_in_front(self):
        win32.activate(self.resolve.hwnd)
        self.until(lambda: win32.foreground() == self.resolve.hwnd)
        spin(300)

    def test_nothing_resolve_does_to_its_window_covers_1nertia(self):
        self.dock_to("right")
        self.resolve_in_front()
        lost = {}
        for command, after in (("tip", "notip"), ("floater", "nofloater"), ("raise", "state"), ("raise", "state")):
            self.resolve(command)
            lost[command] = self.covered(400)
            self.resolve(after)
            lost[command + ", after"] = self.covered(200)
        print("covered for (ms):", lost, file=sys.stderr)
        self.assertEqual(set(lost.values()), {0}, lost)

    def test_moving_the_mouse_to_resolve_keeps_1nertia_in_view(self):
        self.dock_to("right")
        x, y, w, h = win32.rect_of(self.hwnd)
        lost = {}
        for late in ("", "20", "150", "400 600"):
            self.resolve("late " + late)
            ctypes.windll.user32.SetCursorPos(x + w // 2, y + h // 2)
            win32.activate(self.hwnd)
            self.until(lambda: win32.foreground() == self.hwnd)
            spin(200)
            ctypes.windll.user32.SetCursorPos(x - 60, y + h // 2)
            spin(30)
            self.dock.give_focus_back()
            lost[late or "at once"] = self.covered(900)
            self.assertEqual(win32.foreground(), self.resolve.hwnd)
        print("covered for (ms), by how late Resolve raises itself:", lost, file=sys.stderr)
        self.assertEqual(set(lost.values()), {0}, lost)

    def test_a_moment_without_the_panel_doesnt_blink(self):
        self.dock_to("right")
        self.resolve_in_front()
        for _ in range(3):
            self.resolve("blink right 50")
            self.assertEqual(self.covered(400), 0)

    def test_the_mouse_takes_the_shortcuts_back_to_resolve(self):
        self.dock_to("right")
        win32.activate(self.hwnd)
        self.until(lambda: win32.foreground() == self.hwnd)
        x, y, w, h = win32.rect_of(self.hwnd)
        ctypes.windll.user32.SetCursorPos(x + w // 2, y + h // 2)
        spin(100); self.dock.give_focus_back()
        self.assertEqual(win32.foreground(), self.hwnd, "not while the mouse is here")
        ctypes.windll.user32.SetCursorPos(x - 60, y + h // 2)
        spin(100); self.dock.give_focus_back()
        self.until(lambda: win32.foreground() == self.resolve.hwnd)

    def test_the_host_cleans_up_when_1nertia_is_gone(self):
        host = subprocess.Popen([sys.executable, os.path.join(os.path.dirname(HERE), "main.py"), "--dock-host", "right"],
                                stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        self.assertEqual(json.loads(host.stdout.readline())["state"], "shown")
        self.assertTrue(self.resolve("state")["right"]["on"])
        host.stdin.close()
        self.assertEqual(host.wait(5), 0)
        host.stdout.close()
        self.until_closed("right")

    def run_and_close(self):
        """A 1nertia of its own, which docks by itself at startup. Close it with its
        window's close message, as the taskbar does."""
        home = tempfile.mkdtemp(prefix="1nertia_close_")
        env = dict(os.environ, USERPROFILE=home, HOME=home, APPDATA=home)
        code = ("import json, sys; sys.path.insert(0, sys.argv[1]); from core.platform_config import settings_file; "
                "json.dump({'dock_side': 'right', 'welcome_seen': True}, open(settings_file(), 'w'))")
        root = os.path.dirname(HERE)
        subprocess.run([sys.executable, "-c", code, root], env=env, check=True)
        program = subprocess.Popen([sys.executable, os.path.join(root, "main.py")], env=env,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(lambda: program.poll() is None and program.kill())

        def docked():
            place = self.resolve.panel("right")
            return [h for h in win32.visible_windows() if win32.pid_of(h) == program.pid and win32.rect_of(h) == place]
        self.until(docked, 25)
        ctypes.windll.user32.PostMessageW(wintypes.HWND(docked()[0]), 0x10, 0, 0)
        took = self.until(lambda: program.poll() is not None, 10)
        print(f"ended {took:.1f} s after closing", file=sys.stderr)
        self.assertEqual(program.returncode, 0)

    def test_closing_while_docked_ends_the_program_and_closes_the_panel(self):
        self.run_and_close()
        self.until_closed("right")

    def test_closing_while_docked_leaves_a_panel_that_was_open(self):
        self.resolve("toggle right")
        self.run_and_close()
        spin(600)
        self.assertTrue(self.resolve("state")["right"]["on"])

    def test_report(self):
        path = os.path.join(HOME, "report.txt")
        subprocess.run([sys.executable, os.path.join(os.path.dirname(HERE), "main.py"), "--dock-host", "report", path],
                       stdin=subprocess.DEVNULL, timeout=30)
        with open(path, encoding="utf-8") as f:
            text = f.read()
        self.assertIn("btnFusionToggleMetadata", text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
