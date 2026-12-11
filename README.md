# Lantern Leaf Café

A cozy idle game about running a small café kiosk in Japan during autumn. Earn yen from sales, collect tips, and watch the kiosk change as you buy upgrades.

Built with Python and Pygame. In development.

## Run the prototype

Use Python 3.12.

```text
python -m pip install -r requirements.txt
python main.py
```

The title screen has **New Game**, **Settings**, and **Quit**, with **Continue**
when a café save exists. Use the mouse or the arrow keys and Enter. In the
café, click **Pause** or press Escape for **Resume**, **Settings**, and
**Save & Main Menu**. Sales resume when you return to the café. New Game starts with ¥80 and
asks before replacing an existing save. Sales earn ¥10 every
two seconds. Click **Counter Repair** once you have ¥150 to install a yellow
counter with a wooden side shelf and add ¥20 to each future sale.
**Maplewood Sign** costs ¥500, adds ¥50 to each
future sale, and puts up a hanging banner and a sign beside the stall.
Occasionally a sale drops a gold coin. Click
the coin to collect a tip, worth ¥20 before upgrades. **Paper Lantern** costs ¥1,200 and increases
the tip chance from 25% to 27%. Buy up to four **Garden Stools** one at a time
for ¥750 each. Each seat adds ¥25 per sale. **Moka Pot** costs ¥7,000, adds a
coffee maker to the counter, earns an extra ¥200 per sale, and adds ¥20 to new tips.
**Ceramic Cup** appears in the Upgrades list after Counter Repair. Buy up to
five cups for ¥300 each. The first
goes on the left shelf, and the next four go across the counter. Each cup adds
¥30 per sale and ¥5 to new tips. Coins already on the ground keep their value.

The game saves sales, purchases, and collected tips automatically. It also
saves when you return to the title or close the game. Continue restores your
balance, upgrades, individual seats, and any uncollected tip. Sales pause
while you're away. The save is stored in `cafe-save.json` beside your player
preferences.

## Audio

The original synthesized tracks **Maple Morning** and **Lantern Evening**
play in rotation. Forest ambience loops in the café, softens during pause,
and fades out at the title. Menu actions, purchases, and collected tips
have distinct sounds. The game runs silently if audio output is unavailable.

## Settings

- **Display** selects window mode, window size, and frame rate. Fullscreen uses
  the desktop resolution in a borderless window. Confirm a mode change within
  10 seconds or the previous mode returns.
- **Audio** includes **Mute All Sound**, which silences the game and remembers
  your volume levels for when you unmute. Adjust Master, Music, Ambience, and Sound Effects volume in
  5% steps. Changes apply immediately and save with your preferences.
- **Accessibility** adjusts UI scale, text size, and the contrast of focus outlines.
- **Controls** rebinds menu navigation, value adjustment, Confirm, and Back.
  Arrow keys are the primary navigation controls, with W/S/A/D as alternates.
  Select a primary or alternate slot and press a key. Use **Clear Binding** or
  **Cancel** in the prompt as needed. Conflicts offer a swap or move when the
  other action can keep a usable key. Enter and Escape are always available,
  and Tab changes focus. Print Screen is reserved.

Display mode, a chosen window preset, accessibility, and bindings save to your
user preferences. Drag resizing only affects the current session. Restore Defaults
applies to the selected category.

Edit `settings.toml` to change the window title, starting size, or background
images. Use `background` for the menus and `game_background` for the game screen.
Image paths are relative to the settings file. Each background keeps its
proportions as the window changes size, including while you drag a window edge
on Windows. The display mode you choose in Settings is saved separately for
your user account.

## Project layout

- `main.py` launches the game. `game/app.py` manages the window and screen transitions.
- `game/screens/` contains the menus, Settings, and café rendering.
- `game/platform/` contains the Windows resize integration.
- `game/config.py` loads the root-level `settings.toml` and `theme.toml`.
- `assets/` groups backgrounds, fonts, café artwork, and audio by purpose.
- `tests/` contains the automated checks.

`game/controls.py` defines the actions and default bindings. Screen input calls
`bindings.matches(action, key)` so a saved remap changes behavior as well as
the label in Settings. Add new actions here when their gameplay behavior exists.

Edit `theme.toml` to customize the menu palette, button and focus borders,
font sizes, and layout in logical pixels. To use your own font, put the font
file in `assets/fonts/` and set `typography.font_file` to its path relative to
`theme.toml`. The default uses
Pygame's bundled font.
