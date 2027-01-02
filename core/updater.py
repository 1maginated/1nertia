"""Finds, installs and switches to new versions of 1nertia.

An update never touches the version that is running. It is unpacked beside it,
and one small file says which version to open:

    <install folder>/               what install.py put there
    <install folder>/versions/
        1.1.0/                      an update, complete
        active.json                 {"version": "1.1.0", "state": "ok", "previous": ""}

main.py asks pick() first thing, and hands over to the update. So a download
that stops halfway changes nothing, and the version from before is still there
if the new one doesn't open. Settings, presets and themes live elsewhere.

Every address is built here from branding.json. Nothing GitHub answers can send
the download somewhere else, and the file has to match the SHA-256 that GitHub
lists for it. That catches a damaged download. It can't catch a release made by
someone who got into the GitHub account.

Standard library only, no Qt: this runs before anything else is loaded.
"""
import hashlib, http.client, io, json, logging, os, re, shutil, ssl, stat, subprocess, sys, tempfile, time
import urllib.error, urllib.request, zipfile
from collections import namedtuple
from importlib import metadata
from urllib.parse import urlsplit

log = logging.getLogger("mflow")

NEW, TRYING, OK = "new", "trying", "ok"     # unpacked / opened once, not proven / works
_MAX_DOWNLOAD = 50 << 20
_MAX_UNPACKED = 200 << 20
_NEEDED = ("main.py", "branding.json", "core/updater.py", "ui/app.html")
_LAUNCHERS = ("1nertia.lua", "1nertia_Free.py")     # install.py copies these into Resolve

# sha256 is "" when GitHub lists no file we can check
Release = namedtuple("Release", "version tag notes sha256")


class UpdateError(Exception):
    """str() is shown to the user. by_hand: only a normal install will help."""
    def __init__(self, text, by_hand=False):
        super().__init__(text)
        self.by_hand = by_hand


def _brand(folder):
    with open(os.path.join(folder, "branding.json"), encoding="utf-8") as f:
        return json.load(f)


def parse(version):
    """'1.10.2' or 'v1.10.2' -> (1, 10, 2); None for anything else."""
    m = re.fullmatch(r"v?([0-9]{1,5})\.([0-9]{1,5})\.([0-9]{1,5})", str(version))
    return tuple(int(x) for x in m.groups()) if m else None


# ── Which version to open ─────────────────────────────────────────────────────

def root_of(here):
    """The install folder, also when `here` is an update inside it."""
    parent = os.path.dirname(os.path.abspath(here))
    return os.path.dirname(parent) if os.path.basename(parent) == "versions" else os.path.abspath(here)


def _folder(here):
    return os.path.join(root_of(here), "versions")


def read_state(here):
    try:
        with open(os.path.join(_folder(here), "active.json"), encoding="utf-8") as f:
            state = json.load(f)
        return state if isinstance(state, dict) else {}
    except (OSError, ValueError):
        return {}


def _write_state(here, **state):
    path = os.path.join(_folder(here), "active.json")
    temp = f"{path}.{os.getpid()}"
    with open(temp, "w", encoding="utf-8") as f:
        json.dump(state, f)
        f.flush()
        os.fsync(f.fileno())
    _retry(os.replace, temp, path)


def _retry(action, *args):
    """Windows refuses to replace a file while a virus scanner looks at it."""
    for wait in (0.1, 0.3, 0.6, 1.0, 0):
        try:
            return action(*args)
        except PermissionError:
            if not wait:
                raise
            time.sleep(wait)


def _revert(here, state):
    log.warning("[Update] %s didn't open, going back to %s",
                state.get("version"), state.get("previous") or "the installed version")
    state = {"version": state.get("previous") or "", "state": OK, "failed": state.get("version")}
    _write_state(here, **state)
    return state


def pick(here):
    """main.py of the update to open in place of the one in `here`, or None."""
    try:
        if root_of(here) != os.path.abspath(here):
            return None                                 # this is the update
        state = read_state(here)
        if state.get("state") == TRYING:
            state = _revert(here, state)
        version = parse(state.get("version"))
        if not version or version <= parse(_brand(here)["version"]):
            return None
        main = os.path.join(_folder(here), "%d.%d.%d" % version, "main.py")
        if not os.path.isfile(main):
            return None
        if state.get("state") == NEW:
            _write_state(here, **{**state, "state": TRYING})
        return main
    except Exception as e:
        log.warning("[Update] Opening the installed version: %s", e)
        return None


def hand_over(main, name):
    """Run the update's main.py as if it had been started itself."""
    import importlib.util, runpy
    folder, old = os.path.dirname(main), os.path.normcase(root_of(os.path.dirname(main)))
    # core/ and ui/ have no __init__.py, so Python would mix both versions
    sys.path[:] = [folder] + [p for p in sys.path
                              if os.path.normcase(os.path.abspath(p or os.getcwd())) != old]
    for module in [m for m in sys.modules if m.split(".")[0] in ("core", "ui")]:
        del sys.modules[module]
    if name == "__main__":
        sys.argv[0] = main
        runpy.run_path(main, run_name="__main__")
        sys.exit(0)
    spec = importlib.util.spec_from_file_location(name, main)      # 1nertia_Free.py imports main
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)


def confirm(here):
    """The window is up and working: keep this version, tidy up older ones."""
    if root_of(here) == os.path.abspath(here):
        return
    try:
        state, mine = read_state(here), os.path.basename(os.path.abspath(here))
        if state.get("version") != mine or state.get("state") != OK:
            previous = state.get("previous") if state.get("version") == mine else ""
            state = {"version": mine, "state": OK, "previous": previous or ""}
            _write_state(here, **state)
            log.info("[Update] %s works, keeping it", mine)
        for name in os.listdir(_folder(here)):
            path = os.path.join(_folder(here), name)
            left_over = name.startswith(".new-") and time.time() - os.path.getmtime(path) > 86400
            older = parse(name) and parse(name) < parse(mine) and name != state.get("previous")
            if os.path.isdir(path) and (left_over or older):
                shutil.rmtree(path, ignore_errors=True)
    except (OSError, TypeError) as e:
        log.warning("[Update] Could not tidy up: %s", e)


# ── Looking ───────────────────────────────────────────────────────────────────

def cannot_update(here):
    """Why this copy can't update itself, or ""."""
    if getattr(sys, "frozen", False):
        return "This copy can't update itself."
    if os.path.exists(os.path.join(root_of(here), ".git")):
        return "This is a copy of the source code. Update it with git."
    return ""


def latest(here):
    """The newest release if it is newer than this version, else None."""
    brand = _brand(here)
    repo = urlsplit(brand["source_url"]).path.strip("/")
    try:
        data = json.loads(_get(f"https://api.github.com/repos/{repo}/releases/latest", 2 << 20))
        version = parse(data["tag_name"])
        if not version or version <= parse(brand["version"]):
            return None
        name, digest = "%d.%d.%d" % version, ""
        for asset in data["assets"]:
            if asset["name"] == f"{brand['name']}-{name}.zip":
                digest = asset.get("digest") or ""
        m = re.fullmatch(r"sha256:([0-9a-f]{64})", digest)
        return Release(name, data["tag_name"], plain(data.get("body") or ""), m.group(1) if m else "")
    except (KeyError, TypeError, ValueError, AttributeError) as e:
        raise UpdateError("GitHub's answer made no sense. Try again later.") from e


def plain(markdown):
    """Release notes as plain text."""
    text = markdown.replace("\r\n", "\n")
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"(?m)^#+\s*", "", text)
    text = re.sub(r"(?m)^(\s*)[-*]\s+", r"\1• ", text)
    text = re.sub(r"\*\*|`", "", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()[:6000]


def _allowed(url):
    parts = urlsplit(url)
    host = parts.hostname or ""
    return parts.scheme == "https" and (host in ("github.com", "api.github.com")
                                        or host.endswith(".githubusercontent.com"))


class _Redirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not _allowed(newurl):
            raise UpdateError("GitHub sent the download to an unknown address, so it was stopped.")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _get(url, limit, progress=None):
    """The only place that goes online. GitHub sees the name 1nertia and an IP address."""
    if not _allowed(url):
        raise UpdateError("That address isn't allowed.")
    request = urllib.request.Request(url, headers={"User-Agent": "1nertia"})
    try:
        with urllib.request.build_opener(_Redirects).open(request, timeout=20) as r:
            total, data = int(r.headers.get("Content-Length") or 0), bytearray()
            while chunk := r.read(1 << 16):
                data += chunk
                if len(data) > limit:
                    raise UpdateError("The download is far too big, so it was stopped.")
                if progress and total:
                    progress(min(1.0, len(data) / total))
            if len(data) < total:
                raise UpdateError("The download stopped halfway. Try again.")
            return bytes(data)
    except urllib.error.HTTPError as e:
        if e.code in (403, 429):
            raise UpdateError("GitHub is getting too many requests from your network. Try again in an hour.") from e
        raise UpdateError(f"GitHub answered with an error ({e.code}). Try again later.") from e
    except (OSError, http.client.HTTPException) as e:   # no connection, timeout, certificates
        log.warning("[Update] %s: %s", url, e)
        if isinstance(getattr(e, "reason", e), ssl.SSLCertVerificationError):
            raise UpdateError("Python couldn't check GitHub's certificate on this computer.", by_hand=True) from e
        raise UpdateError("Couldn't reach GitHub. Check your connection and try again.") from e


# ── Installing ────────────────────────────────────────────────────────────────

def install(release, here, progress=None):
    """Download, check and unpack. The next start opens it."""
    reason = cannot_update(here)
    if reason:
        raise UpdateError(reason, by_hand=True)
    state = read_state(here)
    target = os.path.join(_folder(here), release.version)
    if state.get("version") == release.version and os.path.isfile(os.path.join(target, "main.py")):
        return                                          # another window did it already
    if not release.sha256:
        raise UpdateError(f"{release.version} has no file that can be checked, so it needs a normal install.",
                          by_hand=True)
    brand = _brand(here)
    name = f"{brand['name']}-{release.version}"
    data = _get(f"{brand['download_url']}/{release.tag}/{name}.zip", _MAX_DOWNLOAD, progress)
    if hashlib.sha256(data).hexdigest() != release.sha256:
        raise UpdateError("The download was damaged, so it wasn't used. Try again.")
    temp = None
    try:
        os.makedirs(_folder(here), exist_ok=True)
        temp = tempfile.mkdtemp(prefix=".new-", dir=_folder(here))
        unpacked = os.path.join(temp, name)
        _unpack(data, name, unpacked)
        _check(unpacked, here, release.version)
        if os.path.isdir(target):
            shutil.rmtree(target)                       # from a try that didn't work
        _retry(os.replace, unpacked, target)
        running = os.path.abspath(here)
        _write_state(here, version=release.version, state=NEW,
                     previous="" if running == root_of(here) else os.path.basename(running))
    except OSError as e:
        log.warning("[Update] Install failed: %s", e)
        raise UpdateError(f"Couldn't write to 1nertia's folder ({e.strerror or type(e).__name__}).") from e
    finally:
        if temp:
            shutil.rmtree(temp, ignore_errors=True)


def _unpack(data, top, dest):
    bad = UpdateError("The download isn't a proper 1nertia release, so it wasn't used.", by_hand=True)
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            entries = z.infolist()
            if sum(e.file_size for e in entries) > _MAX_UNPACKED or len(entries) > 5000:
                raise bad
            for e in entries:
                parts = e.filename.rstrip("/").split("/")
                if parts[0] != top or stat.S_ISLNK(e.external_attr >> 16) or any(
                        p in ("", ".", "..") or p != p.rstrip(". ") or re.search(r'[\\:*?"<>|\x00-\x1f]', p)
                        for p in parts):
                    raise bad
                path = os.path.join(dest, *parts[1:])
                if e.is_dir():
                    os.makedirs(path, exist_ok=True)
                    continue
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, "wb") as f:
                    f.write(z.read(e))
    except (zipfile.BadZipFile, RuntimeError, NotImplementedError, EOFError, ValueError) as e:
        raise bad from e


def _check(folder, here, version):
    """Refuse a version that couldn't work on this computer."""
    brand = None
    if all(os.path.isfile(os.path.join(folder, *n.split("/"))) for n in _NEEDED):
        try:
            brand = _brand(folder)
        except ValueError:
            pass
    if not isinstance(brand, dict) or (brand.get("name"), brand.get("version")) != (_brand(here)["name"], version):
        raise UpdateError("The download isn't the version it says it is, so it wasn't used.", by_hand=True)
    for base, _, names in os.walk(folder):
        for name in names:
            if name.endswith(".py"):
                with open(os.path.join(base, name), "rb") as f:
                    source = f.read()
                try:
                    compile(source, name, "exec")
                except (SyntaxError, ValueError) as e:
                    raise UpdateError(f"{version} needs a newer Python than the one 1nertia uses here.",
                                      by_hand=True) from e
    with open(os.path.join(folder, "requirements.txt"), encoding="utf-8") as f:
        missing = [line for line in f.read().splitlines() if line.strip() and not _have(line)]
    if missing or any(_read(folder, n) != _read(here, n) for n in _LAUNCHERS):
        log.info("[Update] %s needs install.py (missing: %s)", version, missing)
        raise UpdateError(f"{version} changes more than the app itself, so it needs a normal install once.",
                          by_hand=True)


def _read(folder, name):
    try:
        with open(os.path.join(folder, name), "rb") as f:
            return f.read().replace(b"\r\n", b"\n")
    except OSError:
        return None


def _have(requirement):
    """Is 'Package>=1.2.3' installed? Anything more complicated counts as no."""
    m = re.fullmatch(r"\s*([A-Za-z0-9._-]+)\s*(?:>=\s*([0-9.]+))?\s*", requirement.split("#")[0])
    if not requirement.split("#")[0].strip():
        return True
    if not m:
        return False
    try:
        have = metadata.version(m.group(1))
    except metadata.PackageNotFoundError:
        return False
    def numbers(text):
        return [int(n) for n in re.match(r"[0-9.]*", text).group().split(".") if n]
    return numbers(have) >= numbers(m.group(2) or "0")


def open_new(here, seconds=90):
    """Start the installed update and wait until its window works. On a failure
    the version from before is active again."""
    command = [sys.executable, os.path.join(root_of(here), "main.py")]
    version = read_state(here).get("version")
    proc = subprocess.Popen(command, cwd=os.path.expanduser("~"), close_fds=True,
                            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            start_new_session=os.name != "nt")
    end = time.monotonic() + seconds
    while time.monotonic() < end and proc.poll() is None:
        state = read_state(here)
        if state.get("version") == version and state.get("state") == OK:
            return
        time.sleep(0.2)
    if proc.poll() is None:
        proc.kill()
        proc.wait(5)
    state = read_state(here)
    if state.get("version") == version:
        if state.get("state") == OK:
            return                                      # it was up, and someone closed it
        _revert(here, state)
    raise UpdateError(f"{version} didn't open on this computer, so you're still on {_brand(here)['version']}. "
                      "Nothing was changed.", by_hand=True)
