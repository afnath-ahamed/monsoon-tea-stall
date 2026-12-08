from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import pygame

from game import app
from game.menu import Action, Menu, Screen
from game.preferences import load_fullscreen, save_fullscreen


def key(key_code):
    return pygame.event.Event(pygame.KEYDOWN, key=key_code)


class MenuTests(unittest.TestCase):
    def setUp(self):
        pygame.font.init()
        self.addCleanup(pygame.font.quit)
        image = pygame.Surface((200, 100))
        self.menu = Menu("Test Café", image, app.fit_background)

    def test_keyboard_wraps_and_activates_selection(self):
        size = (1280, 720)
        self.menu.handle(key(pygame.K_UP), size, False)
        self.assertEqual(self.menu.handle(key(pygame.K_RETURN), size, False), Action.QUIT)
        self.menu.handle(key(pygame.K_DOWN), size, False)
        self.assertEqual(self.menu.handle(key(pygame.K_RETURN), size, False), Action.START)
        self.menu.show(Screen.SETTINGS)
        self.assertEqual(self.menu.handle(key(pygame.K_ESCAPE), size, False), Action.BACK)

    def test_drawn_buttons_are_clickable_at_wide_and_tall_sizes(self):
        for size in ((1280, 720), (320, 700), (1800, 310)):
            with self.subTest(size=size):
                self.menu.show(Screen.TITLE)
                area, buttons = self.menu.layout(size, False)
                self.assertEqual(self.menu.draw(size, False).get_size(), size)
                for _, action, rect in buttons:
                    position = rect.move(area.topleft).center
                    event = pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=position, button=1)
                    self.assertEqual(self.menu.handle(event, size, False), action)

    def test_display_preference_round_trips_and_handles_bad_data(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "preferences.json"
            self.assertFalse(load_fullscreen(path))
            save_fullscreen(path, True)
            self.assertTrue(load_fullscreen(path))
            path.write_text('{"fullscreen": "yes"}', encoding="utf-8")
            self.assertFalse(load_fullscreen(path))
            path.write_text("{", encoding="utf-8")
            self.assertFalse(load_fullscreen(path))

    def test_startup_and_screen_switching_with_display_change(self):
        frames = []
        original_draw = Menu.draw

        def record(menu, size, fullscreen):
            frames.append((menu.screen, fullscreen))
            assert pygame.display.get_caption()[0] == app.load_settings().title
            return original_draw(menu, size, fullscreen)

        enter = key(pygame.K_RETURN)
        escape = key(pygame.K_ESCAPE)
        events = [[], [key(pygame.K_DOWN), enter], [enter], [], [enter], [],
                  [escape], [enter], [escape], [escape]]
        with TemporaryDirectory() as directory:
            preference_file = Path(directory) / "preferences.json"
            with (
                patch.dict("os.environ", {"SDL_VIDEODRIVER": "dummy"}),
                patch.object(app, "preferences_path", return_value=preference_file),
                patch.object(pygame.event, "get", side_effect=events),
                patch.object(Menu, "draw", record),
            ):
                app.main()
            self.assertTrue(preference_file.is_file())
            self.assertFalse(load_fullscreen(preference_file))
        self.assertEqual(frames, [
            (Screen.TITLE, False), (Screen.SETTINGS, False), (Screen.SETTINGS, True),
            (Screen.SETTINGS, False), (Screen.TITLE, False), (Screen.GAME, False),
            (Screen.TITLE, False),
        ])
