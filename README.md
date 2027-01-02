![1nertia, a curve editor for DaVinci Resolve Studio, with a glowing red easing curve](docs/cover.jpg)

# 1nertia

*Say "inertia".* A curve editor for DaVinci Resolve Fusion, by 1MAGINATED.

Draw an ease, a spring or a bounce, and put it on your Fusion keyframes with one click.

![An easing curve in 1nertia, and the same curve on the keyframes in Resolve](docs/same-curve.jpg)

**Based on [MFlow](https://codeberg.org/MaaruAx/MFlow) by MaaruAx**, which is based on
[FFlow](https://github.com/MisonLarp/Fusion-Flow/) by Mison. 1nertia is a separate project and isn't
affiliated with either of them. [FORK.md](FORK.md) lists what is different.

## What it does

![The 1nertia window with an easing curve](docs/1nertia.png)

- **Twelve curve modes:** easing, spring, elastic, bounce and eight more, including overkeyframe, which adds
  keyframes between the ones you have
- **Presets:** save your own curves, sort them, and move them between computers
- **Timing strip:** see where the layer stands on every frame before you apply
- **Scan All:** finds every animated input in your comp, so you can ease many at once
- **Auto apply:** updates your keyframes in Resolve as you change the curve
- **Docks in Resolve:** the button next to the settings puts 1nertia in the place of the Metadata panel on the
  Fusion page, and it follows that panel as you drag the divider (Windows, experimental)
- **Themes:** the 1nertia look, eight more to pick from, or make your own
- **Keeps up with Resolve:** the window stays responsive while Resolve is busy, and it reconnects after
  you restart Resolve

| | |
|---|---|
| ![A spring with its bounce and speed handles](docs/spring.jpg) | ![A curve with extra points and handles](docs/points.jpg) |
| ![The timing strip under a curve, with one block per frame](docs/timing.jpg) | ![Built-in bounce, overkeyframe and easing presets](docs/presets.jpg) |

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

## Updates

When a new version is out, an **Update** button shows up at the top of the window. Press it, and 1nertia downloads the
version, checks the file and reopens. Your presets, themes and settings stay, and if the new version doesn't open you
keep the one you had. Version 1.0.0 has no button yet, so from there you install the next one as above.

1nertia asks GitHub for the newest version each time it opens. GitHub sees your IP address and the name "1nertia",
and nothing about you or your comps is sent. You can turn that off in **Settings > About**, and check by hand there.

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
