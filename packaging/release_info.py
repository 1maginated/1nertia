"""Release facts for build.bat, sign_release.bat and 1nertia.iss.

    python release_info.py version                     prints 1.0.0
    python release_info.py iss <zip> <dist folder>     writes version.iss

Everything but the size and hash comes from branding.json.
"""
import hashlib, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))


def brand() -> dict:
    with open(os.path.join(HERE, "..", "branding.json"), encoding="utf-8") as f:
        return json.load(f)


def iss_defines(b: dict, zip_path: str, dist: str) -> str:
    sha = hashlib.sha256()
    with open(zip_path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            sha.update(chunk)
    # Inno Setup wants the unpacked size
    size = sum(os.path.getsize(os.path.join(d, name)) for d, _, names in os.walk(dist) for name in names)
    values = {
        "MyAppName": b["name"], "MyAppVersion": b["version"], "MyAppPublisher": b["author"],
        "MyAppURL": b["source_url"], "MySupportURL": b["issues_url"], "DownloadBaseURL": b["download_url"],
        "StandaloneSHA256": sha.hexdigest(),
    }
    lines = ["; Written by release_info.py. Do not edit by hand."]
    lines += [f'#define {k} "{v}"' for k, v in values.items()]
    lines.append(f"#define StandaloneExternalSize {size}")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    if sys.argv[1:] == ["version"]:
        print(brand()["version"])
    elif len(sys.argv) == 4 and sys.argv[1] == "iss":
        with open(os.path.join(HERE, "version.iss"), "w", encoding="utf-8") as f:
            f.write(iss_defines(brand(), sys.argv[2], sys.argv[3]))
    else:
        sys.exit(__doc__)
