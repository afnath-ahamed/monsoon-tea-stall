"""Store player choices separately from the shipped game settings."""

from contextlib import suppress
from dataclasses import asdict, dataclass
import json
import logging
import os
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile

import pygame


FRAME_RATES = (30, 60, 120)
SCALES = (100, 115, 130)
RESERVED_KEYS = (pygame.K_ESCAPE, pygame.K_TAB, pygame.K_RETURN, pygame.K_KP_ENTER,
                 pygame.K_SPACE, pygame.K_UNKNOWN, pygame.K_LSHIFT, pygame.K_RSHIFT,
                 pygame.K_LCTRL, pygame.K_RCTRL, pygame.K_LALT, pygame.K_RALT,
                 pygame.K_LGUI, pygame.K_RGUI)


@dataclass(frozen=True)
class Bindings:
    up: int = pygame.K_UP
    down: int = pygame.K_DOWN
    left: int = pygame.K_LEFT
    right: int = pygame.K_RIGHT


@dataclass(frozen=True)
class Preferences:
    fullscreen: bool = False
    window_size: tuple[int, int] = (1280, 720)
    frame_rate: int = 60
    ui_scale: int = 100
    text_scale: int = 100
    high_contrast: bool = False
    bindings: Bindings = Bindings()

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

    bindings = defaults.bindings
    saved = values.get("bindings")
    if isinstance(saved, dict):
        keys = {name: saved.get(name, value) for name, value in asdict(bindings).items()}
        if (all(type(key) is int and 0 <= key <= 0x7fffffff
                and key not in RESERVED_KEYS and pygame.key.name(key)
                for key in keys.values()) and len(set(keys.values())) == len(keys)):
            bindings = Bindings(**keys)

    return Preferences(
        fullscreen=read_bool("fullscreen"),
        window_size=tuple(size),
        frame_rate=choice("frame_rate", FRAME_RATES),
        ui_scale=choice("ui_scale", SCALES),
        text_scale=choice("text_scale", SCALES),
        high_contrast=read_bool("high_contrast"),
        bindings=bindings,
    )


def save_preferences(path, preferences):
    temporary_path = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=path.parent, mode="w", encoding="utf-8", delete=False) as file:
            temporary_path = Path(file.name)
            json.dump(asdict(preferences), file, indent=2)
        temporary_path.replace(path)
    except OSError:
        logging.getLogger(__name__).warning("Could not save player preferences", exc_info=True)
    finally:
        if temporary_path is not None:
            with suppress(OSError):
                temporary_path.unlink(missing_ok=True)
