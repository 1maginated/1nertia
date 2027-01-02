# Third-party notices

1nertia itself is under the AGPL-3.0, see [LICENSE](LICENSE). It contains or uses:

| Part | Copyright | Licence | Where |
|---|---|---|---|
| MFlow, the program this is based on | MaaruAx, 2026 | AGPL-3.0 | [LICENSE](LICENSE), changes in [FORK.md](FORK.md) |
| FFlow, which MFlow is based on | Mison | CC0-1.0 | github.com/MisonLarp/Fusion-Flow |
| The way 1nertia docks in Resolve: `core/dock_host.py` and `ui/docking.py` follow `FusionDock.cs` and `docking.js` of Fusion Arcade | yealucky, 2027 | MIT | [licenses/Fusion-Arcade-MIT.txt](licenses/Fusion-Arcade-MIT.txt), github.com/yealucky/GamesOnDavinci |
| Monaspace Neon font | GitHub, 2023 | SIL Open Font License 1.1 | [licenses/Monaspace-OFL-1.1.txt](licenses/Monaspace-OFL-1.1.txt) |
| PySide6 and Qt | The Qt Company Ltd. and others | LGPL-3.0 | [licenses/LGPL-3.0.txt](licenses/LGPL-3.0.txt), [licenses/GPL-3.0.txt](licenses/GPL-3.0.txt) |
| Qt WebEngine, which contains Chromium | The Qt Company Ltd., The Chromium Authors and others | LGPL-3.0, and the licences of Chromium's parts | doc.qt.io, "Qt WebEngine Licensing" |

The source download holds the font but not PySide6 or Qt, which `install.py` gets from PyPI.
The Windows standalone build holds PySide6 and Qt as separate, replaceable library files. Their source
code is at code.qt.io.

DaVinci Resolve and Fusion are trademarks of Blackmagic Design. 1nertia is not made or endorsed by
Blackmagic Design, MaaruAx or Mison.
