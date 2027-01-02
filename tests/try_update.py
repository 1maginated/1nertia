"""Tries the update button for real, with a made-up next version.

    python tests/try_update.py              the update works
    python tests/try_update.py --broken     the new version doesn't open
    python tests/try_update.py --damaged    the download is damaged

Opens a copy of 1nertia from a temporary folder, with its own settings. Your
installed 1nertia isn't touched, and nothing is downloaded: the copy gets its
"release" from that same folder. Press Update in the title bar.
"""
import hashlib, importlib.util, io, json, os, shutil, site, subprocess, sys, tempfile, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP = shutil.ignore_patterns(".git", "__pycache__", "docs", "tests", "versions", "venv", ".venv")

LOCAL_GET = '''

def _get(url, limit, progress=None):        # added by tests/try_update.py
    with open(os.path.join({folder!r}, url.rsplit("/", 1)[1]), "rb") as f:
        data = f.read()
    for step in range(1, 11):
        time.sleep({pause})
        if progress:
            progress(step / 10)
    return data
'''


def edit(path, change):
    with open(path, encoding="utf-8") as f:
        text = f.read()
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(change(text))


def set_version(folder, version):
    edit(os.path.join(folder, "branding.json"),
         lambda t: json.dumps({**json.loads(t), "version": version}, indent=2))


def on_start(folder, js):
    edit(os.path.join(folder, "ui", "app.html"),
         lambda t: t.replace("</body>", f"<script>{js}</script></body>"))


def make_zip(folder, top):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for base, _, names in os.walk(folder):
            for name in names:
                path = os.path.join(base, name)
                z.write(path, top + "/" + os.path.relpath(path, folder).replace(os.sep, "/"))
    return out.getvalue()


def release_json(version, data):
    return json.dumps({"tag_name": "v" + version, "body": "## New\r\n\r\n- A made-up version, to try the button.\r\n",
                       "assets": [{"name": f"1nertia-{version}.zip",
                                   "digest": "sha256:" + hashlib.sha256(data).hexdigest()}]}).encode()


def set_up(box, kind="", press=False):
    """Returns the folder with the old version in it."""
    with open(os.path.join(ROOT, "branding.json"), encoding="utf-8") as f:
        now = json.load(f)["version"]
    major, minor, _ = now.split(".")
    version = f"{major}.{int(minor) + 1}.0"
    old, new, served = (os.path.join(box, n) for n in ("installed", "new", "served"))
    os.makedirs(served)
    shutil.copytree(ROOT, old, ignore=SKIP)
    shutil.copytree(ROOT, new, ignore=SKIP)
    set_version(new, version)
    if kind == "broken":
        edit(os.path.join(new, "main.py"), lambda t: "raise SystemExit('made to fail')\n" + t)
    if press:
        on_start(old, "setInterval(()=>{ if(_upd.phase==='available') installUpdate();"
                      " if(_upd.phase==='failed') backend.close_window() }, 300)")
        on_start(new, "setInterval(()=>{ if(updates) backend.close_window() }, 2500)")
    data = make_zip(new, f"1nertia-{version}")
    with open(os.path.join(served, "latest"), "wb") as f:
        f.write(release_json(version, data))
    with open(os.path.join(served, f"1nertia-{version}.zip"), "wb") as f:
        f.write(data[:-100] if kind == "damaged" else data)
    with open(os.path.join(old, "core", "updater.py"), "a", encoding="utf-8") as f:
        f.write(LOCAL_GET.format(folder=served, pause=0 if press else 0.2))
    return old


def environment(box):
    home = os.path.join(box, "home")
    os.makedirs(home)
    return {**os.environ, "PYTHONUSERBASE": site.getuserbase(), "HOME": home, "USERPROFILE": home, "APPDATA": home,
            "LOCALAPPDATA": home, "XDG_CONFIG_HOME": home, "XDG_DATA_HOME": home}


def python():
    """Resolve's menu starts 1nertia with pythonw.exe, which has no console."""
    quiet = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    return quiet if os.path.isfile(quiet) else sys.executable


def main():
    flags = set(sys.argv[1:])
    if flags - {"--broken", "--damaged", "--press"}:
        sys.exit(__doc__)
    if not importlib.util.find_spec("PySide6"):
        sys.path.insert(0, ROOT)
        from install import INSTALL_DIR
        other = os.path.join(INSTALL_DIR, "1nertia_python.txt")
        if not os.path.isfile(other):
            sys.exit("This Python has no PySide6. Run install.py first, or use the Python that 1nertia uses.")
        with open(other, encoding="utf-8") as f:
            other = f.read().strip()
        if os.path.normcase(other) == os.path.normcase(sys.executable):
            sys.exit("PySide6 is missing. Run install.py first.")
        sys.exit(subprocess.run([other, os.path.abspath(__file__), *sys.argv[1:]]).returncode)
    box = tempfile.mkdtemp(prefix="1nertia_try_")
    old = set_up(box, "".join(flags & {"--broken", "--damaged"}).strip("-"), "--press" in flags)
    print("Trying it in", box)
    print("Press the red Update button at the top of the window that opens now.", flush=True)
    code = subprocess.run([python(), os.path.join(old, "main.py")], env=environment(box),
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode
    try:
        with open(os.path.join(old, "versions", "active.json"), encoding="utf-8") as f:
            state = f.read()
    except OSError:
        state = "no update was installed"
    print(f"The first window closed ({code}). Now active: {state}")


if __name__ == "__main__":
    main()
