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


def load_settings(path: Path = PROJECT_ROOT / "settings.toml") -> Settings:
    with path.open("rb") as file:
        game = tomllib.load(file)["game"]
    return Settings(
        game_id=game["id"],
        title=game["title"],
        size=(game["width"], game["height"]),
        background=path.parent / game["background"],
    )
