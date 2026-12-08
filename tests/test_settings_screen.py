from contextlib import ExitStack
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import pygame

from game import app
from game.config import load_settings, load_theme
from game.menu import Screen
from game.preferences import Preferences, load_preferences
from game.settings_screen import Command, SettingsScreen


def key(code):
    return pygame.event.Event(pygame.KEYDOWN, key=code)


class SettingsTests(unittest.TestCase):
    def setUp(self):
        self.preferences = Preferences()
        self.settings = SettingsScreen(load_theme(), self.preferences, ((640, 360), (1280, 720)))

    def test_mouse_targets_follow_the_layout_at_wide_and_narrow_sizes(self):
        for size in ((1280, 720), (640, 960)):
            with self.subTest(size=size):
                self.settings.open()
                area, logical, tabs, _, rows, _ = self.settings.geometry(size, self.preferences)

                def click(point):
                    position = (area.x + round(point[0] * area.width / logical[0]),
                                area.y + round(point[1] * area.height / logical[1]))
                    event = pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=position, button=1)
                    return self.settings.handle(event, size, self.preferences)

                choice = self.settings.choice_rect(rows["frame_rate"])
                self.assertEqual(click((choice.right - 15, choice.centery)).frame_rate, 120)
                click(tabs["Accessibility"].center)
                self.assertEqual(self.settings.category, "Accessibility")
                self.assertTrue(self.settings.reset_available())
                click(tabs["Audio"].center)
                self.assertFalse(self.settings.reset_available())

    def test_category_focus_and_accessibility_reset(self):
        size = (1280, 720)
        self.settings.focus = "Accessibility"
        self.settings.handle(key(pygame.K_RETURN), size, self.preferences)
        self.assertEqual(self.settings.category, "Accessibility")
        changed = self.settings.handle(key(pygame.K_RIGHT), size, self.preferences)
        self.assertEqual(changed.ui_scale, 115)
        changed = replace(changed, frame_rate=120, high_contrast=True)
        restored = self.settings.reset(changed)
        self.assertEqual(restored, replace(self.preferences, frame_rate=120))

    def test_binding_conflict_can_be_cancelled_or_swapped(self):
        size = (1280, 720)
        self.settings.select_category("Controls")
        for decision in (pygame.K_ESCAPE, pygame.K_RETURN):
            self.settings.activate("up", self.preferences)
            self.settings.handle(key(pygame.K_DOWN), size, self.preferences)
            result = self.settings.handle(key(decision), size, self.preferences)
            if decision == pygame.K_ESCAPE:
                self.assertIsNone(result)
            else:
                self.assertEqual(result.bindings.up, pygame.K_DOWN)
                self.assertEqual(result.bindings.down, pygame.K_UP)
            self.assertIsNone(self.settings.conflict)

    def test_display_timeout_restores_the_old_size_without_saving(self):
        with TemporaryDirectory() as directory, patch.dict("os.environ", {"SDL_VIDEODRIVER": "dummy"}):
            path = Path(directory) / "preferences.json"
            pygame.display.init()
            pygame.font.init()
            try:
                with ExitStack() as hook:
                    application = app.Application(load_settings(), load_theme(), path, hook)
                    application.menu.show(Screen.GAME)
                    application.open_settings()
                    size = pygame.display.get_surface().get_size()
                    application.apply(replace(application.preferences, fullscreen=True), now=200)
                    self.assertTrue(application.preview.preferences.fullscreen)
                    self.assertFalse(application.tick_preview(10_199))
                    self.assertFalse(path.exists())
                    with patch.object(application, "set_display", wraps=application.set_display) as display:
                        self.assertTrue(application.tick_preview(10_200))
                        display.assert_called_once_with(size, False)
                    self.assertEqual(load_preferences(path, application.defaults), application.defaults)
                    application.handle(key(pygame.K_ESCAPE), size, 10_201)
                    self.assertEqual(application.menu.screen, Screen.GAME)
            finally:
                pygame.quit()

    def test_display_dialog_can_focus_revert_with_keyboard(self):
        size = (1280, 720)
        self.settings.handle(key(pygame.K_TAB), size, self.preferences, preview=True)
        self.assertIs(
            self.settings.handle(key(pygame.K_RETURN), size, self.preferences, preview=True),
            Command.REVERT,
        )
