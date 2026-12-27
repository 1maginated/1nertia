"""Write app.ico, the icon of the window, the taskbar and the installer.

    python packaging/make_icon.py                 from packaging/icon/
    python packaging/make_icon.py my-icon.png     from one square picture, 256 px or larger

packaging/icon/ holds icon.png and hand-tuned small sizes (16.png, 20.png ...).
To use your own there, replace icon.png and delete the numbered files, or draw them too.
"""
import os
import struct
import sys

from PySide6.QtCore import QBuffer, Qt
from PySide6.QtGui import QImage

HERE = os.path.dirname(os.path.abspath(__file__))
SIZES = (16, 20, 24, 32, 40, 48, 64, 128, 256)


def _load(path):
    image = QImage(path)
    if image.isNull() or image.width() != image.height():
        sys.exit(f"{path} is not a square picture")
    return image.convertToFormat(QImage.Format.Format_ARGB32)


def _entry(image):
    """PNG at 256 px, a bitmap below that: old Windows dialogs read no other small icons."""
    n = image.width()
    if n >= 256:
        buf = QBuffer(); buf.open(QBuffer.OpenModeFlag.WriteOnly); image.save(buf, "PNG")
        return bytes(buf.data())
    rows, mask = [], []
    for y in reversed(range(n)):
        pixels = [image.pixel(x, y) for x in range(n)]
        rows.append(struct.pack(f"<{n}I", *pixels))
        bits = "".join("0" if p >> 24 else "1" for p in pixels).ljust((n + 31) // 32 * 32, "0")
        mask.append(int(bits, 2).to_bytes(len(bits) // 8, "big"))
    return struct.pack("<IiiHHIIiiII", 40, n, n * 2, 1, 32, 0, 0, 0, 0, 0, 0) + b"".join(rows + mask)


def make(source=None, target=os.path.join(os.path.dirname(HERE), "app.ico")):
    folder = os.path.join(HERE, "icon")
    big = _load(source or os.path.join(folder, "icon.png"))
    if big.width() < 256:
        sys.exit("The picture must be 256 px or larger")
    entries = []
    for n in SIZES:
        tuned = os.path.join(folder, f"{n}.png")
        if source is None and os.path.exists(tuned):
            image = _load(tuned)
        else:
            image = big.scaled(n, n, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        entries.append(_entry(image.convertToFormat(QImage.Format.Format_ARGB32)))
    offset, head = 6 + 16 * len(SIZES), struct.pack("<HHH", 0, 1, len(SIZES))
    for n, data in zip(SIZES, entries):
        head += struct.pack("<BBBBHHII", n % 256, n % 256, 0, 0, 1, 32, len(data), offset)
        offset += len(data)
    with open(target, "wb") as f:
        f.write(head + b"".join(entries))
    return target


if __name__ == "__main__":
    print("Wrote", make(*sys.argv[1:2]))
