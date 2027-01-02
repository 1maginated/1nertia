# How 1nertia differs from MFlow

Based on MaaruAx/MFlow `167f6a7`, and changed by 1MAGINATED since November 2026.
MFlow is Copyright (C) 2026 MaaruAx. Everything here is AGPL-3.0.
Changes were written with the help of an AI assistant (Claude).

## Unreleased

**Docks in Resolve, on the Fusion page (Windows, experimental).** The new button next to the settings opens Resolve's
Metadata panel and puts 1nertia exactly over it. Panels > Dock over Media Pool takes the left side instead. 1nertia
follows the divider and the window, hides with the page, stays behind Resolve's menus and behind other programs, and
docks again the next time it starts. Small panels get a layout of their own: the curve, and tabs for presets,
controls and nodes. The button floats the window again where it was, and closes the panel if 1nertia had opened it.

Resolve has no way to add a real panel, so this is 1nertia's own window on top of Resolve's. The method is from
[Fusion Arcade](https://github.com/yealucky/GamesOnDavinci) by yealucky (MIT).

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

**A new look.** White on black, with red for what moves: the curve and the Apply button glow, the buttons next in
line are a darker red without a glow. MFlow's eight themes are still there and keep their own colors.
The icon is new too, an easing curve that lands on a 1. It stands in until 1MAGINATED's own is ready, and
`packaging/make_icon.py` swaps it.

New:

- A timing strip under the curve shows where the layer stands on every frame, for a move of 4 to 60 frames.
- A deleted preset can be brought back with "Undo delete".
- Ctrl+Enter applies the curve, Ctrl+Shift+Enter applies it to the selected inputs.
- Presets can be saved in the ??? and Labs modes. Steps has presets of its own.
- The status line describes the curve in every mode.

Fixed, with three or more keyframes on an input:

- A second Apply in Spring, Bounce and the other physical modes wrote to the next segment instead of the same one.
- Easing after one of those modes only changed a single frame. The filled-in keyframes are now taken out first.
- Squash & Stretch followed the whole animation instead of the segment at the playhead, and did nothing in the
  Steps, ??? and Labs modes.

Fixed in the window:

- Auto apply wrote the curve to Resolve when the app opened or a setting changed, without an edit.
- Renaming a preset to the name it already had deleted it, and renaming onto another name replaced that one.
- After sorting or deleting, a different preset was selected, so pressing Delete again removed that one too.
- Overkeyframe presets were saved without their points. Eleven of the thirteen bundled ones were the same plain curve.
- The Overkeyframe preview showed a different curve from the one that was written.
- The flip button did nothing in Spring, Elastic, Catenary, Pulse, Noise, Resonance, Steps and Labs. It now
  reverses them, and is hidden for Spring and ???, which have no direction.
- Going back to the default theme, Reset and Cancel left colors of the last theme behind.
- Apply right after a change could still use the curve from before it.
- Delete worked on the preset behind an open dialog, and Esc did not close Settings.
- A damaged preset file was replaced by the next save. A copy is now kept as `.damaged`.
- In a narrow window the panels, Compact and settings buttons and part of the right panel were cut off. The bar now
  moves modes into Extras when space runs out, the panels give way, and the window stops at compact size.
- The torn-off curve window ignored the Steps settings. Menus could open partly off screen.
- Preset files exported with a profile name were refused on import.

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
    python tests/docking_on_windows.py        (Windows: docking with real windows)

They use a fake Resolve, so none needs to be running.
