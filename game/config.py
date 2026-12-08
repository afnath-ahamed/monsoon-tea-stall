"""Load project defaults independently of the working directory."""

from dataclasses import dataclass
from pathlib import Path
import tomllib


PROJECT_ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class Settings:
    game_id: str
    title: str
    size: tuple[int, int]
    background: Path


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
        dimensions = (self.panel_width, self.title_height, self.settings_height,
                      self.button_width, self.button_height, self.max_scale)
        if any(value <= 0 for value in dimensions):
            raise ValueError("Theme dimensions and max_scale must be positive")
        if min(self.horizontal_margin, self.vertical_margin, self.button_gap) < 0:
            raise ValueError("Theme margins and button_gap cannot be negative")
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


def load_settings(path: Path = PROJECT_ROOT / "settings.toml") -> Settings:
    with path.open("rb") as file:
        game = tomllib.load(file)["game"]
    return Settings(
        game_id=game["id"],
        title=game["title"],
        size=(game["width"], game["height"]),
        background=path.parent / game["background"],
    )


def load_theme(path: Path = PROJECT_ROOT / "theme.toml") -> Theme:
    with path.open("rb") as file:
        theme = tomllib.load(file)
    typography = theme["typography"]
    font_file = typography.get("font_file")
    return Theme(
        palette=Palette(**theme["palette"]),
        typography=Typography(
            font_file=path.parent / font_file if font_file else None,
            heading_size=typography["heading_size"],
            button_size=typography["button_size"],
        ),
        layout=MenuLayout(**theme["layout"]),
    )
