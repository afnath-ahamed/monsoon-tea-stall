from contextlib import nullcontext
from dataclasses import dataclass
from pathlib import Path
import tomllib

import pygame


PROJECT_ROOT = Path(__file__).resolve().parent


@dataclass(frozen=True)
class Settings:
    title: str
    size: tuple[int, int]
    background: Path


def load_settings(path: Path = PROJECT_ROOT / "settings.toml") -> Settings:
    with path.open("rb") as file:
        game = tomllib.load(file)["game"]
    return Settings(
        title=game["title"],
        size=(game["width"], game["height"]),
        background=path.parent / game["background"],
    )


def background_crop(source_rect, window_size):
    width, height = window_size
    crop = source_rect.copy()
    center = crop.center
    if crop.width * height > crop.height * width:
        crop.width = max(1, round(crop.height * width / height))
    else:
        crop.height = max(1, round(crop.width * height / width))
    crop.center = center
    return crop


def fit_background(image, window_size):
    crop = background_crop(image.get_rect(), window_size)
    return pygame.transform.smoothscale(image.subsurface(crop), window_size)


def main():
    settings = load_settings()
    pygame.display.init()
    try:
        pygame.display.set_mode(settings.size, pygame.RESIZABLE)
        pygame.display.set_caption(settings.title)
        image = pygame.image.load(str(settings.background)).convert()
        live_resize = nullcontext()
        if pygame.display.get_driver() == "windows":
            from windows_resize import repaint_during_resize

            hwnd = pygame.display.get_wm_info()["window"]
            live_resize = repaint_during_resize(hwnd, image, background_crop)
        with live_resize:
            run_window(image)
    finally:
        pygame.quit()


def run_window(image):
    clock = pygame.time.Clock()
    previous_size = None

    while True:
        event_types = {event.type for event in pygame.event.get()}
        if pygame.QUIT in event_types:
            break

        screen = pygame.display.get_surface()
        window_size = screen.get_size()
        if all(window_size):
            resized = window_size != previous_size
            if resized:
                background = fit_background(image, window_size)
                previous_size = window_size
            if resized or event_types & {pygame.WINDOWEXPOSED, pygame.WINDOWRESTORED}:
                screen.blit(background, (0, 0))
                pygame.display.flip()
        clock.tick(60)


if __name__ == "__main__":
    main()
