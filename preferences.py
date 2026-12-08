"""Store player choices separately from the shipped game settings."""

from contextlib import suppress
import json
import logging
import os
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile


def preferences_path(game_id):
    if sys.platform == "win32":
        root = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
    elif sys.platform == "darwin":
        root = Path.home() / "Library" / "Application Support"
    else:
        root = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return root / game_id / "preferences.json"


def load_fullscreen(path):
    try:
        values = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return isinstance(values, dict) and values.get("fullscreen") is True


def save_fullscreen(path, fullscreen):
    temporary_path = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=path.parent, mode="w", encoding="utf-8", delete=False) as file:
            temporary_path = Path(file.name)
            json.dump({"fullscreen": fullscreen}, file)
        temporary_path.replace(path)
    except OSError:
        logging.getLogger(__name__).warning("Could not save the display preference", exc_info=True)
    finally:
        if temporary_path is not None:
            with suppress(OSError):
                temporary_path.unlink(missing_ok=True)
