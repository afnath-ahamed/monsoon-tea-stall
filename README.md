# Lantern Leaf Café

A cozy idle game about running a small café kiosk in Japan during autumn. Earn yen from sales, collect tips, and watch the kiosk change as you buy upgrades.

Built with Python and Pygame. In development.

## Run the prototype

Use Python 3.12.

```text
python -m pip install -r requirements.txt
python main.py
```

The title screen has **Start Game**, **Settings**, and **Quit**. Use the mouse or
use the arrow keys and Enter. Escape returns to the title from Settings or the
game screen. The game screen currently shows the leaf-pattern background.

## Settings

- **Display** selects window mode, window size, and frame rate. Confirm fullscreen
  changes within 10 seconds or the previous mode returns.
- **Audio** shows the status of audio support. Volume controls will appear once
  audio is connected.
- **Accessibility** adjusts UI scale, text size, and the contrast of focus outlines.
- **Controls** rebinds menu movement and value adjustment. Enter or Space confirms,
  Escape goes back, and Tab changes focus.

Display mode, a chosen window preset, accessibility, and bindings save to your
user preferences. Drag resizing only affects the current session. Restore Defaults
applies to the selected category.

Edit `settings.toml` to change the window title, starting size, or background
image. The image path is relative to the settings file. The background keeps its
proportions as the window changes size, including while you drag a window edge
on Windows. The display mode you choose in Settings is saved separately for
your user account.

## Project layout

`main.py` launches the game. `game/app.py` handles the window and screen
transitions, `game/menu.py` handles menu drawing and input, and
`game/config.py` loads the project defaults. Images live in `assets/`
and automated checks in `tests/`.

Edit `theme.toml` to customize the menu palette, button and focus borders,
font sizes, and layout in logical pixels. To use your own font, put the font
file in `assets/` and set `typography.font_file` to its path. The default uses
Pygame's bundled font.
