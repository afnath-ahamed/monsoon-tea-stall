from contextlib import nullcontext
from dataclasses import dataclass
from functools import partial
from pathlib import Path
import tomllib

import pygame

from menu import Action, Menu, Screen
from preferences import load_fullscreen, preferences_path, save_fullscreen


PROJECT_ROOT = Path(__file__).resolve().parent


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
    choices = preferences_path(settings.game_id)
    fullscreen = load_fullscreen(choices)
    windowed_size = settings.size
    pygame.display.init()
    pygame.font.init()
    try:
        fullscreen = open_window(windowed_size, fullscreen)
        pygame.display.set_caption(settings.title)
        image = pygame.image.load(str(settings.background)).convert()
        menu = Menu(settings.title, image, fit_background)
        while True:
            draw_frame = partial(menu.draw, fullscreen=fullscreen)
            live_resize = nullcontext()
            if not fullscreen and pygame.display.get_driver() == "windows":
                from windows_resize import repaint_during_resize

                hwnd = pygame.display.get_wm_info()["window"]
                live_resize = repaint_during_resize(hwnd, draw_frame)
            with live_resize:
                if run_window(menu, fullscreen, draw_frame) is Action.QUIT:
                    break

            if not fullscreen:
                windowed_size = pygame.display.get_surface().get_size()
            fullscreen = open_window(windowed_size, not fullscreen)
            save_fullscreen(choices, fullscreen)
    finally:
        pygame.quit()


def open_window(windowed_size, fullscreen):
    if fullscreen:
        try:
            pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
            return True
        except pygame.error:
            # A display may no longer support the saved fullscreen preference.
            pass
    pygame.display.set_mode(windowed_size, pygame.RESIZABLE)
    return False


def run_window(menu, fullscreen, draw_frame):
    clock = pygame.time.Clock()
    previous_frame = None

    while True:
        events = pygame.event.get()
        screen = pygame.display.get_surface()
        window_size = screen.get_size()
        needs_redraw = False
        for event in events:
            if event.type == pygame.QUIT:
                return Action.QUIT
            if event.type in (pygame.WINDOWEXPOSED, pygame.WINDOWRESTORED):
                needs_redraw = True
            action = menu.handle(event, window_size, fullscreen)
            if action in (Action.QUIT, Action.DISPLAY):
                return action
            if action is Action.START:
                menu.show(Screen.GAME)
            elif action is Action.SETTINGS:
                menu.show(Screen.SETTINGS)
            elif action is Action.BACK:
                menu.show(Screen.TITLE)

        frame_state = (window_size, menu.screen, menu.focus)
        if all(window_size):
            if frame_state != previous_frame or needs_redraw:
                screen.blit(draw_frame(window_size), (0, 0))
                pygame.display.flip()
                previous_frame = frame_state
        clock.tick(60)


if __name__ == "__main__":
    main()
