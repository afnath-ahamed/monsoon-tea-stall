"""Load project defaults independently of the working directory."""

from dataclasses import dataclass, fields
from math import isfinite
from pathlib import Path
import tomllib

import pygame

from .preferences import FRAME_RATES


PROJECT_ROOT = Path(__file__).resolve().parents[1]
ASSET_ROOT = PROJECT_ROOT / "assets"


@dataclass(frozen=True)
class Settings:
    game_id: str
    title: str
    size: tuple[int, int]
    background: Path
    fullscreen: bool
    frame_rate: int
    game_background: Path | None = None

    def __post_init__(self):
        if type(self.frame_rate) is not int or self.frame_rate not in FRAME_RATES:
            choices = ", ".join(map(str, FRAME_RATES))
            raise ValueError(f"display.frame_rate must be one of {choices}")
        if any(type(dimension) is not int or dimension <= 0 for dimension in self.size):
            raise ValueError("game.width and game.height must be positive integers")
        if type(self.fullscreen) is not bool:
            raise ValueError("display.fullscreen must be true or false")
        if not isinstance(self.game_id, str) or not self.game_id.strip():
            raise ValueError("game.id must be a nonempty string")
        if not isinstance(self.title, str) or not self.title.strip():
            raise ValueError("game.title must be a nonempty string")


@dataclass(frozen=True)
class Palette:
    heading_text: str
    button_text: str
    primary_text: str
    panel: str
    panel_border: str
    button: str
    primary_button: str
    button_border: str
    focus_border: str


@dataclass(frozen=True)
class Typography:
    font_file: Path | None
    heading_size: int
    button_size: int

    def __post_init__(self):
        if any(type(size) is not int or size <= 0 for size in (self.heading_size, self.button_size)):
            raise ValueError("Typography font sizes must be positive integers")


@dataclass(frozen=True)
class MenuLayout:
    panel_width: int
    title_height: int
    settings_height: int
    horizontal_margin: int
    vertical_margin: int
    max_scale: float
    heading_y: int
    button_top: int
    button_width: int
    button_height: int
    button_gap: int
    game_button_bottom: int
    game_bottom_margin: int
    panel_border_width: int
    panel_radius: int
    button_border_width: int
    focus_border_width: int
    button_radius: int

    def __post_init__(self):
        for field in fields(self):
            if field.name == "max_scale":
                continue
            value = getattr(self, field.name)
            if type(value) is not int or value < 0:
                raise ValueError(f"layout.{field.name} must be a nonnegative integer")
        for name in ("panel_width", "title_height", "settings_height", "button_width", "button_height"):
            if not getattr(self, name):
                raise ValueError(f"layout.{name} must be positive")
        if type(self.max_scale) not in (int, float) or not isfinite(self.max_scale) or self.max_scale <= 0:
            raise ValueError("layout.max_scale must be a finite positive number")
        if self.button_width > self.panel_width:
            raise ValueError("Theme button_width must fit within panel_width")
        if self.button_top + 3 * self.button_height + 2 * self.button_gap > self.title_height:
            raise ValueError("Theme title_height must fit all three title buttons")
        if self.button_top + 2 * self.button_height + self.button_gap > self.settings_height:
            raise ValueError("Theme settings_height must fit both settings buttons")


@dataclass(frozen=True)
class Theme:
    palette: Palette
    typography: Typography
    layout: MenuLayout
    settings_row: str
    settings_selected: str
    settings_hover: str
    settings_active_accent: str
    strong_focus: str


def load_settings(path: Path = PROJECT_ROOT / "settings.toml") -> Settings:
    with path.open("rb") as file:
        data = tomllib.load(file)
    game = data["game"]
    display = data.get("display", {})
    if not isinstance(game, dict) or not isinstance(display, dict):
        raise ValueError("game and display must be TOML tables")
    game_background = game.get("game_background")
    return Settings(
        game_id=game["id"],
        title=game["title"],
        size=(game["width"], game["height"]),
        background=path.parent / game["background"],
        fullscreen=display.get("fullscreen", False),
        frame_rate=display.get("frame_rate", 60),
        game_background=path.parent / game_background if game_background else None,
    )


def load_theme(path: Path = PROJECT_ROOT / "theme.toml") -> Theme:
    with path.open("rb") as file:
        theme = tomllib.load(file)
    typography = theme["typography"]
    screen = theme.get("settings_screen", {})
    if not isinstance(typography, dict) or not isinstance(screen, dict):
        raise ValueError("typography and settings_screen must be TOML tables")
    font_file = typography.get("font_file")
    palette = Palette(**theme["palette"])
    screen_colors = {
        "settings_row": screen.get("row", "#f8efe2"),
        "settings_selected": screen.get("selected", "#f8e1c1"),
        "settings_hover": screen.get("hover", "#f2e8d9"),
        "settings_active_accent": screen.get("active_accent", "#a66238"),
        "strong_focus": screen.get("strong_focus", "#181321"),
    }
    colors = {f"palette.{field.name}": getattr(palette, field.name) for field in fields(palette)}
    colors.update({f"settings_screen.{name.removeprefix('settings_')}": color
                   for name, color in screen_colors.items()})
    for name, color in colors.items():
        try:
            if not isinstance(color, str):
                raise TypeError("expected a color string")
            pygame.Color(color)
        except (TypeError, ValueError) as error:
            raise ValueError(f"{name} must be a valid color, got {color!r}") from error
    return Theme(
        palette=palette,
        typography=Typography(
            font_file=path.parent / font_file if font_file else None,
            heading_size=typography["heading_size"],
            button_size=typography["button_size"],
        ),
        layout=MenuLayout(**theme["layout"]),
        **screen_colors,
    )
