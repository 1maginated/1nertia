"""Name, version and links of this app. All of it comes from branding.json.

The file and folder names (1nertia.lua, %APPDATA%\\1nertia, ...) are written
out where they are used, because Resolve and existing installs depend on them.

No Qt here: the installer scripts import this too.
"""
import json, os, sys

_ROOT = getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

with open(os.path.join(_ROOT, "branding.json"), encoding="utf-8") as _f:
    BRAND = json.load(_f)

APP_NAME = BRAND["name"]
VERSION = BRAND["version"]                      # X.Y.Z, what Windows expects

# The page asks for one of these by key. It never passes an address.
LINKS = {
    "source": BRAND["source_url"],
    "issues": BRAND["issues_url"],
    "store": BRAND["store_url"],
    "original": BRAND["original_url"],
    "download": BRAND["source_url"] + "/releases/latest",
}


def for_page() -> dict:
    """What the interface shows."""
    return {k: BRAND[k] for k in ("name", "version", "author", "credit")}
