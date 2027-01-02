"""The update button: what the page asks for, and what it shows meanwhile.

The page calls a slot and then reads state() until nothing is busy any more.
Downloading and waiting happen on a thread, never on the UI thread.
"""
import json, logging, os, threading
from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtWidgets import QApplication

from core import updater
from core.branding import VERSION

log = logging.getLogger("mflow")
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUSY = ("checking", "downloading", "opening")


class Updates(QObject):
    _opening = Signal()         # the new version is starting beside this one
    _opened = Signal()          # the new version's window is up
    _stayed = Signal()          # it isn't, so this window carries on

    def __init__(self, window, backend):
        super().__init__(window)
        self._win = window
        self._backend = backend
        self._release = None
        self._state = {"phase": "idle"}
        self._opening.connect(self._make_room)
        self._opened.connect(self._close)
        self._stayed.connect(self._carry_on)

    @Slot(result=str)
    def state(self):
        """{phase, version, notes, progress, text, by_hand}. phase is idle, checking,
        latest, available, downloading, opening, reopen or failed."""
        return json.dumps({"current": VERSION, **self._state})

    @Slot()
    def page_ready(self):
        """The page is up and talking to us, so this version works."""
        updater.confirm(HERE)
        if self._backend._settings.get("check_updates", True) and not updater.cannot_update(HERE):
            self._start("checking", self._check, True)

    @Slot()
    def check(self):
        reason = updater.cannot_update(HERE)
        if reason:
            self._state = {"phase": "failed", "text": reason}
        else:
            self._start("checking", self._check, False)

    @Slot()
    def install(self):
        if self._release:
            self._start("downloading", self._install, self._release)

    def _start(self, phase, job, *args):
        if self._state["phase"] in BUSY:
            return
        self._state = {**self._about(), "phase": phase}
        threading.Thread(target=self._run, args=(job, *args), daemon=True).start()

    def _run(self, job, *args):
        try:
            job(*args)
        except updater.UpdateError as e:
            log.warning("[Update] %s", e)
            self._state = {**self._about(), "phase": "failed", "text": str(e), "by_hand": e.by_hand}
        except Exception:
            log.exception("[Update] Unexpected error")
            self._state = {**self._about(), "phase": "failed", "by_hand": True,
                           "text": "Something went wrong. The Debug Console has the details."}

    def _about(self):
        r = self._release
        return {"version": r.version, "notes": r.notes} if r else {}

    # ── on the thread ─────────────────────────────────────────────────────────

    def _check(self, quiet):
        try:
            self._release = updater.latest(HERE)
        except updater.UpdateError as e:
            if not quiet:
                raise
            log.info("[Update] No check this time: %s", e)
            self._state = {"phase": "idle"}
            return
        if quiet and self._release and updater.read_state(HERE).get("failed") == self._release.version:
            self._release = None            # it didn't open here, so don't offer it every time
            self._state = {"phase": "idle"}
            return
        self._state = {**self._about(), "phase": "available" if self._release else "latest"}

    def _install(self, release):
        about = self._about()

        def progress(part):
            self._state = {**about, "phase": "downloading", "progress": part}
        updater.install(release, HERE, progress)
        if self._backend._is_free_mode:     # we live inside Resolve's own script
            self._state = {**about, "phase": "reopen"}
            return
        self._state = {**about, "phase": "opening"}
        self._opening.emit()
        try:
            updater.open_new(HERE)
        except updater.UpdateError:
            self._stayed.emit()
            raise
        self._opened.emit()

    # ── on the UI thread ──────────────────────────────────────────────────────

    def _make_room(self):
        """Only one window can have the global hotkey, or a place inside Resolve."""
        self._win._unregister_global_hotkey()
        docking = getattr(self._backend, "_docking", None)
        if docking:
            docking.undock()

    def _close(self):
        log.info("[Update] The new version is open, closing %s", VERSION)
        self._win.close()
        QApplication.closeAllWindows()          # a torn-off curve window
        QApplication.quit()

    def _carry_on(self):
        if getattr(self._backend, "_docking", None):
            self._backend.dock_again()
        if self._backend._settings.get("global_scan_hotkey", False):
            self._win._register_global_hotkey()
