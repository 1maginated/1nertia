<img src="packaging/icon/icon.png" width="96" alt="">

# 1nertia

![The 1nertia window with an easing curve](docs/1nertia.png)

*Say "inertia".* A curve editor for DaVinci Resolve Fusion, by 1MAGINATED.

Draw an ease, a spring or a bounce, and put it on your Fusion keyframes with one click.

**Based on [MFlow](https://codeberg.org/MaaruAx/MFlow) by MaaruAx**, which is based on
[FFlow](https://github.com/MisonLarp/Fusion-Flow/) by Mison. 1nertia is a separate project and isn't
affiliated with either of them. [FORK.md](FORK.md) lists what is different.

## What it does

- **Nine curve modes:** bezier, spring, elastic, bounce, catenary, pulse, noise, resonance and overkeyframe,
  which adds keyframes between the ones you have
- **Presets:** save your own curves, sort them, and move them between computers
- **Timing strip:** see where the layer stands on every frame before you apply
- **Scan All:** finds every animated input in your comp, so you can ease many at once
- **Auto apply:** updates your keyframes in Resolve as you change the curve
- **Themes:** the 1nertia look, eight more to pick from, or make your own
- **Keeps up with Resolve:** the window stays responsive while Resolve is busy, and it reconnects after
  you restart Resolve

## What you need

| | |
|---|---|
| **Resolve** | DaVinci Resolve **Studio** 18 or newer |
| **Free Resolve** | Only 21.0 or older. Resolve 21.1 made Python scripts Studio-only, so 1nertia can't run on newer free versions |
| **Python** | 3.9 or newer, from [python.org](https://www.python.org/downloads/). The Microsoft Store version won't work |
| **System** | Tested on Windows 11. The macOS and Linux paths come from MFlow and haven't been tested in 1nertia |

## Install

1. Download the source code and unzip it.
2. Run `python install.py` in that folder.
3. In Resolve, open **Workspace > Scripts > 1nertia**.

[INSTALL.txt](INSTALL.txt) has the manual steps. To remove it, run `python uninstall.py`.

Already using MFlow? Both can stay installed. 1nertia copies your MFlow presets, themes and settings the
first time it starts.

## Help and bugs

Open an [issue](https://github.com/1maginated/1nertia/issues) with your Resolve version and what happened.
The Debug Console in Settings shows a log you can paste. Please don't ask MaaruAx or Mison for help with 1nertia.

## Licence

[AGPL-3.0](LICENSE), the same as MFlow. You may use, share, change and sell it, as long as you pass on the
source code and the same rights. It comes with no warranty.
[THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md) covers the font and libraries.

DaVinci Resolve is a trademark of Blackmagic Design, which has nothing to do with this project.

---

More from 1MAGINATED: [project files and overlays for Resolve](https://imaginated.gumroad.com/)
