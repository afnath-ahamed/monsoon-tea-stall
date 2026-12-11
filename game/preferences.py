"""Store player choices separately from the shipped game settings."""

from contextlib import suppress
from dataclasses import asdict, dataclass
import json
import logging
import os
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile

from .controls import BINDINGS_VERSION, Bindings, load_bindings


FRAME_RATES = (30, 60, 120)
SCALES = (100, 115, 130)
VOLUMES = tuple(range(0, 101, 5))
AUDIO_FIELDS = ("master_volume", "music_volume", "ambience_volume", "effects_volume")


@dataclass(frozen=True)
class Preferences:
    fullscreen: bool = False
    window_size: tuple[int, int] = (1280, 720)
    frame_rate: int = 60
    ui_scale: int = 100
    text_scale: int = 100
    high_contrast: bool = False
    bindings: Bindings = Bindings()
    master_volume: int = 80
    music_volume: int = 55
    ambience_volume: int = 50
    effects_volume: int = 70
    mute_all_sound: bool = False


def preferences_path(game_id):
    if sys.platform == "win32":
        root = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
    elif sys.platform == "darwin":
        root = Path.home() / "Library" / "Application Support"
    else:
        root = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return root / game_id / "preferences.json"


def load_preferences(path, defaults):
    try:
        values = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return defaults
    if not isinstance(values, dict):
        return defaults

    def read_bool(name):
        value = values.get(name)
        return value if type(value) is bool else getattr(defaults, name)

    def choice(name, options):
        value = values.get(name)
        return value if type(value) is int and value in options else getattr(defaults, name)

    size = values.get("window_size")
    if not (isinstance(size, list) and len(size) == 2
            and all(type(value) is int and 0 < value <= 65535 for value in size)):
        size = defaults.window_size

    return Preferences(
        fullscreen=read_bool("fullscreen"),
        window_size=tuple(size),
        frame_rate=choice("frame_rate", FRAME_RATES),
        ui_scale=choice("ui_scale", SCALES),
        text_scale=choice("text_scale", SCALES),
        high_contrast=read_bool("high_contrast"),
        mute_all_sound=read_bool("mute_all_sound"),
        bindings=load_bindings(
            values.get("bindings"), defaults.bindings,
            legacy=values.get("bindings_version", 1) == 1,
        ),
        **{field: choice(field, VOLUMES) for field in AUDIO_FIELDS},
    )


def save_preferences(path, preferences):
    values = asdict(preferences)
    values["bindings"] = preferences.bindings.to_saved()
    values["bindings_version"] = BINDINGS_VERSION
    try:
        write_json(path, values)
    except OSError:
        logging.getLogger(__name__).warning("Could not save player preferences", exc_info=True)
        return False
    return True


def write_json(path, values):
    temporary_path = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=path.parent, mode="w", encoding="utf-8", delete=False) as file:
            temporary_path = Path(file.name)
            json.dump(values, file, indent=2)
        temporary_path.replace(path)
    finally:
        if temporary_path is not None:
            with suppress(OSError):
                temporary_path.unlink(missing_ok=True)
