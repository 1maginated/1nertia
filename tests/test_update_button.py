"""The update button, its dialog and the line in Settings."""
import os, sys, unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_backend as tb
import ui.updates
from core.updater import Release, UpdateError

NEXT = Release("1.1.0", "v1.1.0", "New\n\n• <b>Docks</b> into Resolve", "0" * 64)


class UpdateButtonTest(unittest.TestCase):
    setUpClass = classmethod(tb.BackendTest.__dict__["setUpClass"].__func__)
    tearDownClass = classmethod(tb.BackendTest.__dict__["tearDownClass"].__func__)
    js, wait = tb.BackendTest.js, tb.BackendTest.wait

    def setUp(self):
        self.js("closeWelcome();0")
        self.updates = self.win._updates
        self.fake = {n: mock.patch.object(ui.updates.updater, n, **how).start() for n, how in {
            "cannot_update": {"return_value": ""}, "latest": {"return_value": NEXT}, "install": {}, "open_new": {},
            "confirm": {}, "read_state": {"return_value": {}}}.items()}
        self.closed = mock.patch.object(self.updates, "_win").start().close
        mock.patch.object(ui.updates, "QApplication").start()
        self.addCleanup(mock.patch.stopall)
        self.addCleanup(self.js, "$('upd-dlg').classList.remove('open');closeSettings();0")
        self.updates._state, self.updates._release = {"phase": "idle"}, None
        self.js("followUpdate();0")

    def shown(self, element):
        return self.js(f"$('{element}').offsetParent !== null")

    def opening(self):
        """What the page does when the app starts."""
        self.js("updates.page_ready();followUpdate();0")
        tb.spin(600)

    def test_a_new_version_shows_a_button_and_nothing_pops_up(self):
        self.assertFalse(self.shown("btn-update"))
        self.opening()
        self.assertEqual(self.js("$('btn-update').textContent"), "Update to 1.1.0")
        self.assertFalse(self.shown("upd-go"))
        self.js("openUpdate();0")
        self.assertIn("<b>Docks</b>", self.js("$('upd-notes').textContent"), "notes are text, never HTML")
        self.assertTrue(self.shown("upd-go"))
        self.assertFalse(self.shown("upd-page"))

    def test_no_button_when_there_is_nothing_to_offer(self):
        for name, answer in (("latest", None), ("read_state", {"failed": "1.1.0"}), ("cannot_update", "git")):
            with mock.patch.object(ui.updates.updater, name, return_value=answer):
                self.updates._release = None
                self.opening()
                self.assertFalse(self.shown("btn-update"), name)
        self.fake["latest"].side_effect = UpdateError("offline")
        self.opening()
        self.assertEqual(self.js("_upd.phase"), "idle", "a check nobody asked for fails quietly")

    def test_the_setting_stops_the_check(self):
        self.js("openSettings(); $('s-updates').checked=false; saveSettings();0")
        tb.spin(200)
        self.fake["latest"].reset_mock()
        self.opening()
        self.fake["latest"].assert_not_called()
        self.js("openSettings();0")
        self.assertFalse(self.js("$('s-updates').checked"))
        self.js("$('s-updates').checked=true; saveSettings();0")
        tb.spin(200)
        self.opening()
        self.fake["latest"].assert_called_once()

    def test_check_in_settings(self):
        self.js("openSettings();checkUpdate();0")
        self.wait("$('upd-dlg').classList.contains('open')")
        self.assertEqual(self.js("document.elementFromPoint(innerWidth/2, innerHeight/2).closest('#upd-dlg') !== null"), True)
        self.js("closeUpdate();0")
        for answer, text in ((None, "You have the newest version."), (UpdateError("No internet"), "No internet")):
            self.updates._release = None
            self.fake["latest"].return_value, self.fake["latest"].side_effect = \
                (None, answer) if isinstance(answer, Exception) else (answer, None)
            self.js("checkUpdate();0")
            self.wait(f"$('about-update-text').textContent==={text!r}")

    def press(self):
        self.opening()
        self.js("openUpdate();installUpdate();0")

    def test_update_closes_this_window_once_the_new_one_is_open(self):
        self.press()
        self.wait("_upd.phase==='opening'")
        tb.spin(200)
        self.fake["install"].assert_called_once()
        self.fake["open_new"].assert_called_once()
        self.closed.assert_called_once()

    def test_it_cannot_be_started_twice_or_closed_halfway(self):
        import threading
        go = threading.Event()
        self.addCleanup(go.set)
        self.fake["install"].side_effect = lambda *a: go.wait(5)
        self.press()
        self.js("installUpdate();closeUpdate();0")
        tb.spin(300)
        self.assertEqual(self.fake["install"].call_count, 1)
        self.assertTrue(self.shown("upd-bar"))
        self.assertFalse(self.shown("upd-go"))

    def test_a_failure_says_what_happened_and_what_to_do(self):
        for name, error, button in (("install", UpdateError("Damaged"), "upd-go"),
                                    ("open_new", UpdateError("Didn't open", by_hand=True), "upd-page"),
                                    ("install", RuntimeError("bug"), "upd-page")):
            self.updates._state = {"phase": "idle"}
            self.fake[name].side_effect = error
            self.press()
            self.wait("_upd.phase==='failed'")
            self.assertTrue(self.shown(button), error)
            self.assertFalse(self.shown({"upd-go": "upd-page", "upd-page": "upd-go"}[button]), error)
            self.assertTrue(self.js("$('upd-text').textContent"))
            self.fake[name].side_effect = None
        self.closed.assert_not_called()

    def test_inside_resolves_own_script_it_asks_for_a_restart(self):
        with mock.patch.object(self.backend, "_is_free_mode", True):
            self.press()
            self.wait("_upd.phase==='reopen'")
        self.fake["open_new"].assert_not_called()
        self.assertIn("open it again", self.js("$('upd-text').textContent"))

    def test_fits_a_narrow_window(self):
        self.addCleanup(self.win.resize, 940, 580)
        self.opening()
        for width in (940, 571, 460):
            self.win.resize(width, 420)
            self.js("openUpdate();0")
            tb.spin(250)
            self.assertEqual(self.js("""[...document.querySelectorAll('#titlebar *,#upd-dlg *')].filter(e => e.offsetParent &&
                (e.getBoundingClientRect().right > innerWidth || e.getBoundingClientRect().bottom > innerHeight)).map(e=>e.id).join()"""), "", width)


if __name__ == "__main__":
    unittest.main()
