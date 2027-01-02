"""Finding, checking and switching to an update. No Qt and no network needed,
except for the last class, which opens real windows."""
import hashlib, io, json, os, subprocess, sys, tempfile, unittest, zipfile
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, ROOT]
from core import updater
from core.updater import NEW, OK, TRYING, Release, UpdateError
import try_update


def make_zip(files):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        for name, text in files.items():
            z.writestr(name, text)
    return out.getvalue()


class UpdaterTest(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = os.path.join(d.name, "1nertia")
        self.write(self.app("1.0.0"), self.root)
        self.online = {}                                # address -> bytes or an exception
        self.addCleanup(mock.patch.stopall)
        mock.patch.object(updater, "_get", self.get).start()

    def get(self, url, limit, progress=None):
        answer = self.online[url]
        if isinstance(answer, Exception):
            raise answer
        return answer

    @staticmethod
    def app(version, **files):
        return {"branding.json": json.dumps({
                    "name": "1nertia", "version": version, "source_url": "https://github.com/1maginated/1nertia",
                    "download_url": "https://github.com/1maginated/1nertia/releases/download"}),
                "main.py": f"print({version!r})\n", "core/updater.py": "", "ui/app.html": "<html>",
                "requirements.txt": "", "1nertia.lua": "-- lua\n", "1nertia_Free.py": "", **files}

    @staticmethod
    def write(files, folder):
        for name, text in files.items():
            path = os.path.join(folder, *name.split("/"))
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)

    def publish(self, version, data=None, **files):
        """Puts a release online and returns what the app finds."""
        if data is None:
            data = make_zip({f"1nertia-{version}/{n}": t for n, t in self.app(version, **files).items()})
        self.online[f"https://github.com/1maginated/1nertia/releases/download/v{version}/1nertia-{version}.zip"] = data
        self.online["https://api.github.com/repos/1maginated/1nertia/releases/latest"] = \
            try_update.release_json(version, data)
        return updater.latest(self.root)

    def folder(self, version):
        return os.path.join(self.root, "versions", version)

    def refused(self, release, by_hand, *words):
        with self.assertRaises(UpdateError) as e:
            updater.install(release, self.root)
        self.assertEqual(e.exception.by_hand, by_hand, e.exception)
        for w in words:
            self.assertIn(w, str(e.exception))
        self.assertIsNone(updater.pick(self.root), "the old version must still open")
        self.assertEqual([n for n in os.listdir(os.path.join(self.root, "versions"))]
                         if os.path.isdir(os.path.join(self.root, "versions")) else [], [], "left files behind")


class Looking(UpdaterTest):
    def test_only_a_newer_version_counts(self):
        for version, newer in (("1.0.0", False), ("0.9.9", False), ("1.0.1", True), ("1.10.0", True), ("2.0.0", True)):
            self.assertEqual(bool(self.publish(version)), newer, version)

    def test_odd_answers(self):
        api = "https://api.github.com/repos/1maginated/1nertia/releases/latest"
        for answer in (b"", b"[]", b"{}", b'{"tag_name": "v9.0.0", "assets": [1]}'):
            self.online[api] = answer
            with self.assertRaises(UpdateError):
                updater.latest(self.root)
        for tag in ("nightly", "v1.2", "../../x", "v9.0.0-beta", 7):
            self.online[api] = json.dumps({"tag_name": tag, "assets": []}).encode()
            self.assertIsNone(updater.latest(self.root))

    def test_a_release_without_our_file_needs_a_normal_install(self):
        self.online["https://api.github.com/repos/1maginated/1nertia/releases/latest"] = \
            b'{"tag_name": "v1.1.0", "assets": [{"name": "other.zip", "digest": "sha256:%s"}]}' % (b"0" * 64)
        self.refused(updater.latest(self.root), True, "normal install")

    def test_notes_become_plain_text(self):
        self.assertEqual(updater.plain("## New\r\n\r\n- **Dock** it, see [docs](https://x.y)\r\n![a](b)\r\n- `Esc`"),
                         "New\n\n• Dock it, see docs\n\n• Esc")


class Online(unittest.TestCase):
    def test_only_github_over_https(self):
        for url in ("https://api.github.com/x", "https://github.com/x",
                    "https://release-assets.githubusercontent.com/x?sig=1"):
            self.assertTrue(updater._allowed(url), url)
        for url in ("http://github.com/x", "https://github.com.evil.example/x", "https://evil.example/github.com",
                    "https://evilgithubusercontent.com/x", "file:///etc/passwd", "https://github.com@evil.example/"):
            self.assertFalse(updater._allowed(url), url)

    def test_a_redirect_elsewhere_is_stopped(self):
        request = updater.urllib.request.Request("https://github.com/x")
        with self.assertRaises(UpdateError):
            updater._Redirects().redirect_request(request, None, 302, "", {}, "https://evil.example/x")

    def test_failures_are_explained(self):
        from urllib.error import HTTPError, URLError
        import ssl
        for error, by_hand, words in (
                (URLError("no route"), False, "Couldn't reach GitHub"), (TimeoutError(), False, "Couldn't reach GitHub"),
                (HTTPError("u", 403, "", {}, None), False, "too many requests"),
                (HTTPError("u", 500, "", {}, None), False, "500"),
                (URLError(ssl.SSLCertVerificationError("x")), True, "certificate")):
            with mock.patch.object(updater.urllib.request.OpenerDirector, "open", side_effect=error):
                with self.assertRaises(UpdateError) as e:
                    updater._get("https://github.com/x", 10)
            self.assertIn(words, str(e.exception))
            self.assertEqual(e.exception.by_hand, by_hand)

    def test_size_limit_and_short_download(self):
        for body, length, words in ((b"x" * 20, 20, "too big"), (b"x" * 5, 9, "halfway")):
            reply = mock.MagicMock()
            reply.__enter__.return_value = reply
            reply.headers = {"Content-Length": str(length)}
            reply.read = io.BytesIO(body).read
            with mock.patch.object(updater.urllib.request.OpenerDirector, "open", return_value=reply):
                with self.assertRaises(UpdateError) as e:
                    updater._get("https://github.com/x", 10)
            self.assertIn(words, str(e.exception))


class Installing(UpdaterTest):
    def test_opens_after_the_install_and_leaves_the_old_files_alone(self):
        def old():
            return [updater._read(self.root, n) for n in ("main.py", "branding.json")]
        before = old()
        updater.install(self.publish("1.1.0"), self.root)
        main = updater.pick(self.root)
        self.assertEqual(main, os.path.join(self.folder("1.1.0"), "main.py"))
        self.assertEqual(old(), before)
        self.assertEqual(sorted(os.listdir(os.path.join(self.root, "versions"))), ["1.1.0", "active.json"])

    def test_a_damaged_download_is_not_used(self):
        r = self.publish("1.1.0")
        self.refused(r._replace(sha256=hashlib.sha256(b"x").hexdigest()), False, "damaged")

    def test_no_connection(self):
        r = self.publish("1.1.0")
        for url in self.online:
            self.online[url] = UpdateError("offline")
        self.refused(r, False, "offline")

    def test_bad_zips(self):
        good = {f"1nertia-1.1.0/{n}": t for n, t in self.app("1.1.0").items()}
        link = zipfile.ZipInfo("1nertia-1.1.0/link")
        link.external_attr = 0o120777 << 16
        for data in (b"not a zip", make_zip({**good, "1nertia-1.1.0/../../x.py": ""}), make_zip({**good, "/x": ""}),
                     make_zip({**good, "other/x": ""}), make_zip({**good, "1nertia-1.1.0/a\\..\\b": ""}),
                     make_zip({**good, "1nertia-1.1.0/C:x": ""}), make_zip({**good, "1nertia-1.1.0/x. /y": ""}),
                     make_zip({**good, link: "/etc/passwd"}), make_zip({"1nertia-1.1.0/main.py": ""}), make_zip({})):
            self.refused(self.publish("1.1.0", data), True)

    def test_the_file_must_be_the_version_it_claims(self):
        self.refused(self.publish("1.2.0", make_zip(
            {f"1nertia-1.2.0/{n}": t for n, t in self.app("1.1.0").items()})), True, "version")

    def test_what_the_button_cannot_do(self):
        self.refused(self.publish("1.1.0", **{"ui/x.py": "def f(:"}), True, "newer Python")
        self.refused(self.publish("1.1.0", **{"requirements.txt": "surely-not-installed>=1"}), True, "normal install")
        self.refused(self.publish("1.1.0", **{"1nertia.lua": "-- changed"}), True, "normal install")
        with open(os.path.join(self.root, ".git"), "w"):
            pass
        self.refused(self.publish("1.1.0"), True, "git")

    def test_requirements(self):
        with mock.patch.object(updater.metadata, "version", return_value="6.10.1"):
            for line, have in (("PySide6>=6.5.0", True), ("PySide6", True), ("PySide6>=6.11", False), ("", True),
                               ("# note", True), ("PySide6>=6.5,<7", False), ("x; python_version<'4'", False)):
                self.assertEqual(updater._have(line), have, line)

    def test_a_full_disk_changes_nothing(self):
        r = self.publish("1.1.0")
        with mock.patch.object(updater, "_unpack", side_effect=OSError(28, "No space left on device")):
            self.refused(r, False, "No space left")


class Switching(UpdaterTest):
    def state(self, **state):
        os.makedirs(os.path.join(self.root, "versions"), exist_ok=True)
        updater._write_state(self.root, **state)

    def update(self, version, here=None):
        updater.install(self.publish(version), here or self.root)
        updater.pick(self.root)
        updater.confirm(self.folder(version))

    def test_a_version_that_never_opened_is_dropped_on_the_next_start(self):
        self.update("1.1.0")
        updater.install(self.publish("1.2.0"), self.folder("1.1.0"))
        self.assertIn("1.2.0", updater.pick(self.root))             # opens, and crashes
        self.assertIn("1.1.0", updater.pick(self.root))
        self.assertEqual(updater.read_state(self.root)["failed"], "1.2.0")
        updater.install(self.publish("1.2.0"), self.folder("1.1.0"))
        self.assertIn("1.2.0", updater.pick(self.root), "can be tried again")

    def test_keeps_the_version_from_before_and_removes_older_ones(self):
        self.update("1.1.0")
        self.update("1.2.0", self.folder("1.1.0"))
        self.update("1.3.0", self.folder("1.2.0"))
        self.assertEqual(sorted(os.listdir(os.path.join(self.root, "versions"))), ["1.2.0", "1.3.0", "active.json"])
        updater.confirm(self.folder("1.3.0"))
        self.assertTrue(os.path.isdir(self.folder("1.2.0")))

    def test_a_normal_install_of_a_newer_version_wins(self):
        self.update("1.1.0")
        for version, opens in (("1.0.9", True), ("1.1.0", False), ("1.2.0", False)):
            self.write({"branding.json": self.app(version)["branding.json"]}, self.root)
            self.assertEqual(bool(updater.pick(self.root)), opens, version)

    def test_damaged_or_odd_state(self):
        self.update("1.1.0")
        path = os.path.join(self.root, "versions", "active.json")
        for text in ("", "{", "[]", '{"version": 7}', '{"version": "../../x", "state": "ok"}', '{"version": "9.9.9"}'):
            with open(path, "w") as f:
                f.write(text)
            self.assertIsNone(updater.pick(self.root), text)

    def test_the_update_itself_looks_no_further(self):
        self.update("1.1.0")
        self.assertIsNone(updater.pick(self.folder("1.1.0")))
        self.assertEqual(updater.root_of(self.folder("1.1.0")), self.root)

    def test_another_window_already_installed_it(self):
        r = self.publish("1.1.0")
        self.update("1.1.0")
        self.online.clear()
        updater.install(r, self.root)
        self.assertEqual(updater.read_state(self.root)["state"], OK)

    def open_new(self, main, seconds=20):
        """Runs `main` as the new version and returns the error, if any."""
        self.write({"main.py": main}, self.root)
        self.state(version="1.1.0", state=NEW, previous="")
        try:
            updater.open_new(self.root, seconds)
        except UpdateError as e:
            return e

    def test_waits_until_the_new_window_works(self):
        works = ("import json, time; time.sleep(.3)\n"
                 f"open({os.path.join(self.root, 'versions', 'active.json')!r}, 'w').write("
                 "json.dumps({'version': '1.1.0', 'state': 'ok'})); time.sleep(.5)")
        self.assertIsNone(self.open_new(works))

    def test_goes_back_when_the_new_version_stops_or_hangs(self):
        for main, seconds in (("raise SystemExit(1)", 20), ("import time; time.sleep(30)", 1)):
            e = self.open_new(main, seconds)
            self.assertTrue(e.by_hand)
            self.assertEqual(updater.read_state(self.root), {"version": "", "state": OK, "failed": "1.1.0"})


class HandOver(unittest.TestCase):
    """Old and new code must never mix, whatever was loaded before."""
    def test_as_a_program_and_as_a_module(self):
        with tempfile.TemporaryDirectory() as d:
            new = os.path.join(d, "versions", "1.1.0")
            for folder, version in ((d, "old"), (new, "new")):
                os.makedirs(os.path.join(folder, "core"))
                with open(os.path.join(folder, "core", "part.py"), "w") as f:
                    f.write(f"WHO = {version!r}")
            with open(os.path.join(d, "core", "gone.py"), "w") as f:
                f.write("")
            with open(os.path.join(new, "main.py"), "w") as f:
                f.write("import os, sys\nsys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))\n"
                        "from core.part import WHO\ntry:\n import core.gone\n WHO='mixed'\nexcept ImportError: pass\n"
                        "print(__name__, WHO)")
            start = (f"import sys; sys.path[:0] = [{ROOT!r}]; from core import updater; sys.path[0] = {d!r}\n"
                     "del sys.modules['core']; import core.part, core.gone\n")
            for end, expect in ((f"updater.hand_over({os.path.join(new, 'main.py')!r}, '__main__'); print('went on')",
                                 "__main__ new"),
                                (f"updater.hand_over({os.path.join(new, 'main.py')!r}, 'main'); from main import WHO",
                                 "main new")):
                out = subprocess.run([sys.executable, "-c", start + end], capture_output=True, text=True)
                self.assertEqual(out.stdout.strip(), expect, out.stderr)


class Releasing(unittest.TestCase):
    def test_everything_an_update_needs_is_in_the_repository(self):
        for name in updater._NEEDED + updater._LAUNCHERS + ("requirements.txt",):
            self.assertTrue(os.path.isfile(os.path.join(ROOT, *name.split("/"))), name)
        with open(os.path.join(ROOT, "requirements.txt"), encoding="utf-8") as f:
            for line in f.read().splitlines():
                self.assertRegex(line, r"^([A-Za-z0-9._-]+(>=[0-9.]+)?)?\s*(#.*)?$", "the update button can't read this")

    def test_the_version_is_one_the_button_understands(self):
        self.assertTrue(updater.parse(updater._brand(ROOT)["version"]))


class NormalInstall(unittest.TestCase):
    """install.py over a copy that updated itself."""
    def test_replaces_updates_and_keeps_the_users_files(self):
        with tempfile.TemporaryDirectory() as home:
            data, source = os.path.join(home, "1nertia"), os.path.join(home, "unzipped")
            try_update.shutil.copytree(ROOT, source, ignore=try_update.SKIP)
            files = {"versions/9.0.0/main.py": "", "versions/active.json": '{"version": "9.0.0", "state": "ok"}',
                     "profiles/Default/easing.json": "[1]", "themes/Mine.json": "{}",
                     "themes/Nord-MFlow.json": "changed", "settings.json": "{}"}
            UpdaterTest.write(files, data)
            # one folder for the app and the user's data, as on macOS
            env = {**os.environ, "HOME": home, "USERPROFILE": home, "APPDATA": home, "LOCALAPPDATA": home,
                   "XDG_DATA_HOME": home, "XDG_CONFIG_HOME": home,
                   "PYTHONIOENCODING": "utf-8"}
            out = subprocess.run([sys.executable, "-c",
                                  "import subprocess, sys, runpy\n"
                                  "sys.modules['platformdirs'] = None\n"     # it would find the real folder
                                  "ok = type('R', (), dict(returncode=0, stdout='ok', stderr=''))\n"
                                  "real = subprocess.run\n"
                                  "subprocess.run = lambda c, *a, **k: real(c, *a, **k) if 'platform' in c[-1] else ok\n"
                                  f"runpy.run_path({os.path.join(source, 'install.py')!r}, run_name='__main__')"],
                                 env=env, input="\n\nn\nn\n\n", capture_output=True,
                                 encoding="utf-8", timeout=120)
            self.assertTrue(os.path.isfile(os.path.join(data, "main.py")), out.stdout[-1500:] + out.stderr[-1500:])
            self.assertFalse(os.path.exists(os.path.join(data, "versions")))
            for name in files:
                if not name.startswith("versions"):
                    with open(os.path.join(data, *name.split("/"))) as f:
                        self.assertEqual(f.read(), files[name], name)
            self.assertTrue(os.path.isfile(os.path.join(data, "themes", "Dracula-MFlow.json")))


class RealWindows(unittest.TestCase):
    """The whole way: press the button, wait for the new window, close the old one."""
    def run_it(self, kind):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) if sys.version_info >= (3, 10) \
                else tempfile.TemporaryDirectory() as box:
            old = try_update.set_up(box, kind, press=True)
            env = {**try_update.environment(box), "QT_QPA_PLATFORM": "offscreen"}
            done = subprocess.run([try_update.python(), os.path.join(old, "main.py")], env=env, timeout=120,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            self.assertEqual(done.returncode, 0)
            with open(os.path.join(box, "home", ".1nertia", "1nertia.log"), encoding="utf-8") as f:
                return updater.read_state(old), f.read()

    def setUp(self):
        try:
            import PySide6  # noqa
        except ImportError:
            self.skipTest("needs PySide6")

    def test_a_good_update(self):
        state, log = self.run_it("")
        self.assertEqual(state.get("state"), OK)
        self.assertTrue(state.get("version"))
        self.assertIn("The new version is open", log)

    def test_one_that_does_not_open(self):
        state, log = self.run_it("broken")
        self.assertEqual(state.get("version"), "")
        self.assertIn("you're still on", log)

    def test_a_damaged_one(self):
        state, log = self.run_it("damaged")
        self.assertEqual(state, {})
        self.assertIn("damaged", log)


if __name__ == "__main__":
    unittest.main()
