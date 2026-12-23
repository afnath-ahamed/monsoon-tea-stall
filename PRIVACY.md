# Privacy policy

Lantern Leaf Café is a local desktop game. The application does not transmit player information to external systems, and it contains no account registration, advertising, analytics or telemetry features.

## Local data

The game stores the following files in the player profile on your device.

| File | Contents and purpose |
| --- | --- |
| `cafe-save.json` | Café balance, purchased upgrades, pending tip and sale timing, used by Continue. |
| `preferences.json` | Display, audio, accessibility and key-binding preferences. |
| `cafe-session.lock` | Local file used to prevent simultaneous game sessions from writing to the same profile. |

The default profile folder is `%APPDATA%\lantern-leaf-cafe` on Windows, `~/Library/Application Support/lantern-leaf-cafe` on macOS, and `$XDG_CONFIG_HOME/lantern-leaf-cafe` or `~/.config/lantern-leaf-cafe` on Linux. The game keeps this data locally until the player removes it or starts a new café where applicable.

## Removing the game or its data

Close the game before deleting files. To uninstall the portable Windows release, delete its extracted folder. To remove saved progress and settings as well, delete the player profile folder. Removing that folder permanently removes local progress and preferences.

## Downloads and support

The project uses GitHub to host source code, releases and issue reporting. Visiting GitHub or voluntarily posting an issue is subject to [GitHub's privacy statement](https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement).

Questions about the game's data handling can be raised through the [project's issue tracker](https://github.com/afnath-ahamed/monsoon-tea-stall/issues). Avoid including personal information or private files in public issues.
