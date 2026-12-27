# How 1nertia differs from MFlow

Based on MaaruAx/MFlow `167f6a7`, and changed by 1MAGINATED since November 2026.
MFlow is Copyright (C) 2026 MaaruAx. Everything here is AGPL-3.0.
Changes were written with the help of an AI assistant (Claude).

## 1nertia 1.0.0 (2026-12-27)

The fork now has its own name, so it can't be mistaken for MFlow, and both can be installed side by side.

- Own files and folders: `1nertia.lua`, `1nertia_path.txt`, `%APPDATA%\1nertia`, `~/.1nertia`. MFlow's presets,
  themes and settings are copied on the first start.
- Name, version and links live in `branding.json`.
- The Windows installer names 1MAGINATED as publisher and downloads from this project's releases. It used to
  name MMarket and download from MaaruAx's storage.
- Help links go to this project. MaaruAx's release signing key is gone, since it can't vouch for these builds.
- Licence texts for the font, PySide6 and Qt are included and shipped with every build.
- Settings has an About section with the credits, the licence and the source code.
- Free Resolve 21.1 and later can't run Python scripts, so the free launcher is off by default and labelled for
  21.0 or older.

## MFlow 2.7.0-fork.2 (2026-12-25)

**MFlow finds Resolve again after Resolve was closed and reopened.** Programs started from inside
Resolve can inherit its network sockets. If one is still open when Resolve closes or crashes (MFlow
itself, or a plug-in's preset browser), Blackmagic's script server keeps listing the dead Resolve and
sends every script to it, even after restarting everything else. MFlow now reads that list itself and
connects to the Resolve that is really running (`core/script_server.py`).

Also fixed:

- `MFlow.lua` no longer hands Resolve's sockets to MFlow. Its silent-launch script also never compiled,
  so the menu entry did nothing.
- A closed Resolve is noticed while MFlow is in the background, and when a new one is already open.
- While Resolve is still loading, MFlow no longer starts a helper process every 5 seconds.
- Helper processes that were stuck connecting stayed behind after MFlow was closed.
- "Export settings" did nothing. Failed exports were reported as successful.
- Importing settings applied the frame rate, density and playhead options only after a restart.
- Settings are written atomically, so a crash can't leave a damaged file.
- Profile names such as `A:B` or `..` broke saving or wrote outside the profiles folder.
- Loading `fusionscript` directly, the fallback for a missing scripting module, never worked on Windows.
- Python 3.13 and 3.14 are found. Routine messages are no longer logged as warnings.

## MFlow 2.7.0-fork.1 (2026-12-22)

**The window no longer freezes while Resolve is busy.** Resolve's scripting library blocks the whole
Python process during every call, so any slow answer froze MFlow, most visibly when bringing it to the
front. All calls now happen in a separate helper process (`core/fusion_host.py`).

Also fixed:

- Scanning a large comp takes a fraction of a second instead of up to a minute.
- Scan no longer lists 3D, mask, audio and colour-curve connections as animated. Applying to them failed.
- The page stopped receiving updates ("Connecting…" forever) when MFlow connected after its window opened.
- Picking a composition by hand: "Comp not found", clips missing from the list, wrong clip names.
- The GPU acceleration setting had no effect.
- Studio is recognised as Studio on Resolve 21.
- Steps and Labs easing wrote about 24 times too many keyframes.
- Overframe handles were read back as absolute positions; they are offsets.
- Overframe handle resync never reached the main window.
- MFlow opens at once instead of waiting for Resolve, and retries without starting a process every 15 s.
- Resolve installs outside `Program Files` are found (upstream PR #7).

## Tests

    python -m unittest discover tests

They use a fake Resolve, so none needs to be running.
