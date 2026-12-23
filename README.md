<h1 align="center">Lantern Leaf Café</h1>

<p align="center"><strong>Cozy Idle Café Game · Python &amp; Pygame</strong></p>

<p align="center">
  <img src="docs/lantern-leaf-cafe-banner.png" alt="Lantern Leaf Café promotional banner featuring the cat barista and an illustrated café screen" width="100%">
</p>

<p align="center">
  Grow a tiny café in autumnal Japan. Collect tips, upgrade your stall, and watch it change as you play.
</p>

<p align="center">
  <a href="https://github.com/afnath-ahamed/monsoon-tea-stall/releases/latest"><img src="https://img.shields.io/github/v/release/afnath-ahamed/monsoon-tea-stall?label=Release&amp;color=7a3529" alt="Latest release"></a>
  <a href="#quick-start"><img src="https://img.shields.io/badge/Run_from_source-7a3529" alt="Run from source"></a>
  <a href="#development"><img src="https://img.shields.io/badge/Project_guide-695783" alt="Project guide"></a>
  <a href="https://github.com/afnath-ahamed/monsoon-tea-stall/actions/workflows/tests.yml"><img src="https://github.com/afnath-ahamed/monsoon-tea-stall/actions/workflows/tests.yml/badge.svg?branch=main" alt="Tests on main"></a>
</p>

<p align="center">
  <a href="https://docs.python.org/3.12/"><img src="https://img.shields.io/badge/Python-3.12-3776AB?logo=python&amp;logoColor=white" alt="Python 3.12 documentation"></a>
  <a href="https://pypi.org/project/pygame/2.6.1/"><img src="https://img.shields.io/badge/Pygame-2.6.1-2d6a4f" alt="Pygame 2.6.1 on PyPI"></a>
</p>

## Download

Download the Windows 64-bit ZIP from [GitHub Releases](https://github.com/afnath-ahamed/monsoon-tea-stall/releases/latest), extract it, and open **Lantern Leaf Cafe.exe**. Python is included in the executable. Saves and preferences live in the player profile and persist across updates.

See the [code signing policy](docs/code-signing.md) and [privacy policy](PRIVACY.md). The current Windows release is unsigned.

## Play

1. Select **New Game** to start with ¥80. Sales earn ¥10 every two seconds at the start.
2. Click gold coins to collect tips. The starting tip is worth ¥20.
3. Buy upgrades to improve sales, tips, and the appearance of the stall.
4. Press **Esc** to pause. Choose **Save & Main Menu** to leave and **Continue** to pick up later.

### Upgrades

| Upgrade | Cost | Effect |
| --- | ---: | --- |
| Counter Repair | ¥150 | Adds a yellow counter and side shelf. Sales earn ¥20 more. |
| Ceramic Cup | ¥300 each | Unlocks after Counter Repair. Buy up to five. Each adds ¥30 per sale and ¥5 to new tips. |
| Maplewood Sign | ¥500 | Adds a hanging banner and a shop sign. Sales earn ¥50 more. |
| Garden Stool | ¥750 each | Buy up to four. Each adds ¥25 per sale. |
| Paper Lantern | ¥1,200 | Raises the tip chance from 25% to 27%. |
| Moka Pot | ¥7,000 | Adds ¥200 per sale and ¥20 to new tips. |

An uncollected coin keeps the value it had when it appeared. Sales pause while the café is paused or closed.

## Controls and settings

| Action | Default controls |
| --- | --- |
| Navigate menus | Mouse, Up and Down, or W and S |
| Adjust a setting | On-screen arrows, Left and Right, or A and D |
| Confirm | Click, Enter, or Space |
| Go back or pause the café | Esc |
| Move focus in Settings | Tab or Shift+Tab |

- **Display** offers windowed and borderless fullscreen modes and 30, 60, or 120 FPS limits. Confirm a mode change within 10 seconds to keep it.
- **Audio** offers a **Game Sound** switch and separate Master, Music, Ambience, and Sound Effects levels. Switch it off to silence the game, or on to restore your saved levels. The soundtrack rotates between *Maple Morning* and *Lantern Evening*, and forest ambience softens during pause.
- **Accessibility** lets you adjust UI scale, text size, and focus contrast.
- **Controls** lets you edit primary and alternate menu bindings. Enter and Esc remain available as fallbacks.

**Restore Defaults** applies to the selected category. Settings persist across restarts. A manual window resize applies to the current session.

## Quick start

Lantern Leaf Café is a desktop game built with Python and Pygame. Install Python 3.12, then download or clone this repository and open a terminal in the project folder.

### Windows PowerShell

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

### macOS and Linux

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python main.py
```

If your virtual environment is already active and the dependencies are installed, run `python main.py`.

## Saves and preferences

The game saves automatically after sales, purchases, and collected tips. It also saves on **Save & Main Menu** and when closing from the café. **Continue** restores your balance, upgrades, and any uncollected tip. **New Game** asks before replacing an existing save.

| System | Profile folder |
| --- | --- |
| Windows | `%APPDATA%\lantern-leaf-cafe` |
| macOS | `~/Library/Application Support/lantern-leaf-cafe` |
| Linux | `$XDG_CONFIG_HOME/lantern-leaf-cafe` or `~/.config/lantern-leaf-cafe` when unset |

The profile contains `cafe-save.json` for progress and `preferences.json` for settings.

## Development

| Path | Purpose |
| --- | --- |
| [`main.py`](main.py) | Launches the game. |
| [`game/`](game/) | Application loop, economy, saves, and audio. |
| [`game/screens/`](game/screens/) | Menus, settings, and café rendering. |
| [`game/platform/`](game/platform/) | Windows resize integration. |
| [`assets/`](assets/) | Backgrounds, sprites, fonts, and audio. |
| [`tests/`](tests/) | Automated regression tests. |
| [`scripts/build_windows.py`](scripts/build_windows.py) | Builds the versioned Windows executable and release ZIP. |

Edit [`settings.toml`](settings.toml) to customize shipped window defaults and backgrounds. Edit [`theme.toml`](theme.toml) for menu colors, typography, and layout. Background and custom font paths are relative to the TOML file that defines them.

Run the tests from the repository root with the environment active. The [GitHub Actions workflow](.github/workflows/tests.yml) runs the suite on Windows and Ubuntu.

```sh
python -m unittest discover -s tests -v
```

### Build the Windows release

On 64-bit Windows with Python 3.12 and the virtual environment active, run:

```powershell
python -m pip install -r requirements-build.txt
python scripts/build_windows.py
```

The build creates the executable, a versioned Windows ZIP with credits and license notices, and a SHA-256 checksum in `dist/`. To rebuild with your own Pygame build, install that library into the same virtual environment before running the build script.

The [Windows release workflow](.github/workflows/windows-release.yml) also builds and verifies unsigned Windows artifacts on GitHub-hosted runners. Run it from the Actions tab or push a version tag matching the game's version. Publishing a release remains a separate maintainer action.

## License

The original source code and associated documentation are available under the [MIT license](LICENSE). Artwork, audio, fonts and third-party materials follow their [separate rights and licenses](ASSET-LICENSES.md).

## Font credits

Fredoka Bold is distributed with its [SIL Open Font License](assets/fonts/Fredoka-OFL.txt).

## Audio credits

The forest ambience is adapted from [Birdsong morning 01](https://commons.wikimedia.org/wiki/File:Birdsong_morning_01.ogg) by Martin Thurnherr. The recording was trimmed, crossfaded, filtered, and level-adjusted for looping. The adapted [forest loop](assets/audio/ambience/forest.ogg) is distributed under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
