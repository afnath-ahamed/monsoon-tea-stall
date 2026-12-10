"""Load bundled café artwork with actionable errors."""

import pygame

from .config import PROJECT_ROOT


class ArtworkError(ValueError):
    pass


def load_artwork(filename, *, alpha=True):
    try:
        image = pygame.image.load(PROJECT_ROOT / "assets" / filename)
        return image.convert_alpha() if alpha else image.convert()
    except (OSError, pygame.error) as error:
        raise ArtworkError(f"Could not load assets/{filename}.") from error
