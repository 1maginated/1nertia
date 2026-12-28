"""Name, links, licence files and the first-run import from MFlow. No Qt needed."""
import json, os, re, subprocess, sys, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from core import branding, platform_config


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return f.read()


class Branding(unittest.TestCase):
    def test_page_gets_every_field_it_shows(self):
        used = set(re.findall(r'data-brand="(\w+)"', read("ui", "app.html")))
        self.assertTrue(used)
        self.assertLessEqual(used, set(branding.for_page()))

    def test_page_only_asks_for_known_links(self):
        keys = set(re.findall(r"openLink\('(\w+)'\)", read("ui", "app.html")))
        self.assertEqual(keys, set(branding.LINKS))

    def test_nothing_points_at_the_original_projects_services(self):
        for path in ("packaging/1nertia.iss", "packaging/build.bat", "packaging/sign_release.bat",
                     "install.py", "README.md"):
            text = read(*path.split("/"))
            for service in ("r2.dev", "discord", "ko-fi", "MMarket", "3B4859FFA12947974836ADB48130B8F7C0C7FAEB"):
                self.assertNotIn(service, text, path)

    def test_licences_ship_with_both_builds(self):
        for path in ("packaging/1nertia.iss", "packaging/1nertia.spec"):
            text = read(*path.split("/"))
            for name in ("LICENSE", "FORK.md", "THIRD-PARTY-NOTICES.md", "licenses", "branding.json"):
                self.assertIn(name, text, path)

    def test_installer_sources_exist(self):
        for src in re.findall(r'^Source: "\.\.\\([^"]+)"', read("packaging", "1nertia.iss"), re.M):
            folder, _, name = src.replace("\\", "/").rpartition("/")
            pattern = re.compile(re.escape(name).replace(r"\*", ".*") + "$")
            self.assertTrue(any(pattern.match(f) for f in os.listdir(os.path.join(ROOT, folder))), src)


class ReleaseInfo(unittest.TestCase):
    def test_version_iss_defines_what_the_installer_uses(self):
        sys.path.insert(0, os.path.join(ROOT, "packaging"))
        import release_info
        with tempfile.TemporaryDirectory() as d:
            zip_path = os.path.join(d, "a.zip")
            with open(zip_path, "wb") as f:
                f.write(b"abc")
            os.mkdir(os.path.join(d, "dist"))
            with open(os.path.join(d, "dist", "x"), "wb") as f:
                f.write(b"12345")
            text = release_info.iss_defines(release_info.brand(), zip_path, os.path.join(d, "dist"))
        self.assertIn("StandaloneExternalSize 5\n", text)
        self.assertIn("ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad", text)
        iss = read("packaging", "1nertia.iss")
        defined = set(re.findall(r"#define (\w+)", text + iss))
        self.assertLessEqual(set(re.findall(r"\{#(\w+)\}", iss)), defined)

    def test_version_command(self):
        out = subprocess.run([sys.executable, os.path.join(ROOT, "packaging", "release_info.py"), "version"],
                             capture_output=True, text=True, check=True).stdout.strip()
        self.assertRegex(out, r"^\d+\.\d+\.\d+$")


class ImportFromMFlow(unittest.TestCase):
    def setUp(self):
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.old = os.path.join(self._dir.name, "MFlow")
        self.new = os.path.join(self._dir.name, "1nertia")
        os.makedirs(os.path.join(self.old, "profiles", "Default"))
        os.makedirs(os.path.join(self.new, "themes"))      # the installer makes this one
        self._write(self.old, "profiles/Default/easing.json", [1])
        self._write(self.old, "main.py", "program file")

    def _write(self, base, name, data):
        with open(os.path.join(base, *name.split("/")), "w", encoding="utf-8") as f:
            json.dump(data, f)

    def _settings(self):
        with open(os.path.join(self.new, "settings.json"), encoding="utf-8") as f:
            return json.load(f)

    def test_copies_user_data_and_leaves_mflow_alone(self):
        self._write(self.old, "settings.json", {"bake_fps": 60, "theme": "", "mode_colors": {"easing": "#9ccfd8"}})
        platform_config._import_mflow_data(self.old, self.new)
        self.assertEqual(self._settings(), {"bake_fps": 60, "theme": ""})
        self.assertTrue(os.path.isfile(os.path.join(self.new, "profiles", "Default", "easing.json")))
        self.assertFalse(os.path.exists(os.path.join(self.new, "main.py")))
        with open(os.path.join(self.old, "settings.json"), encoding="utf-8") as f:
            self.assertIn("mode_colors", json.load(f))

    def test_keeps_colours_of_a_chosen_theme(self):
        self._write(self.old, "settings.json", {"theme": "Nord-MFlow", "mode_colors": {"easing": "#fff"}})
        platform_config._import_mflow_data(self.old, self.new)
        self.assertIn("mode_colors", self._settings())

    def test_runs_once(self):
        self._write(self.old, "settings.json", {"bake_fps": 60})
        self._write(self.new, "settings.json", {"bake_fps": 24})
        platform_config._import_mflow_data(self.old, self.new)
        self.assertEqual(self._settings(), {"bake_fps": 24})

    def test_the_icon_has_every_size_windows_asks_for(self):
        with open(os.path.join(ROOT, "app.ico"), "rb") as f:
            data = f.read()
        count = int.from_bytes(data[4:6], "little")
        sizes = {data[6 + 16 * i] or 256 for i in range(count)}
        self.assertLessEqual({16, 24, 32, 48, 256}, sizes)


if __name__ == "__main__":
    unittest.main()
