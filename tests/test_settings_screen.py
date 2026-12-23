from contextlib import ExitStack
from dataclasses import replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import DEFAULT, call, patch

import pygame

from game import app
from game.config import load_settings, load_theme
from game.controls import ControlAction, MENU_ACTIONS, assignable
from game.screens.menu import Action, Menu, Screen
from game.preferences import Preferences, load_preferences, save_preferences
from game.screens.settings_screen import Command, SettingsScreen


def key(code):
    return pygame.event.Event(pygame.KEYDOWN, key=code)


class SettingsTests(unittest.TestCase):
    def setUp(self):
        self.preferences = Preferences()
        self.settings = SettingsScreen(load_theme(), self.preferences, ((640, 360), (1280, 720)))

    def draw_settings(self, size, preferences):
        if not pygame.font.get_init():
            pygame.font.init()
            self.addCleanup(pygame.font.quit)
        self.settings.draw(pygame.Surface(size), preferences)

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
                click(tabs["Audio"].center)
                audio_area, audio_size, _, _, audio_rows, _ = self.settings.geometry(size, self.preferences)
                self.assertEqual((audio_area, audio_size), (area, logical))
                self.assertLess(max(row.bottom for row in audio_rows.values()), logical[1] - 134)
                mute = self.settings.choice_rect(audio_rows["mute_all_sound"])
                sound_option = self.settings.options(self.preferences)[0]
                self.assertEqual(sound_option.label, "Game Sound")
                self.assertEqual(self.settings.value_label(sound_option, self.preferences), "On")
                muted = click(mute.center)
                self.assertTrue(muted.mute_all_sound)
                self.assertEqual(self.settings.value_label(sound_option, muted), "Off")
                enabled = self.settings.handle(key(pygame.K_RETURN), size, muted)
                self.assertFalse(enabled.mute_all_sound)
                self.assertEqual(self.settings.value_label(sound_option, enabled), "On")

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

    def test_settings_tab_indicators_separate_active_hover_and_keyboard_focus(self):
        pygame.font.init()
        self.addCleanup(pygame.font.quit)
        theme = self.settings.theme
        for size in ((1373, 819), (863, 968)):
            with self.subTest(size=size):
                self.settings.open()
                frame = pygame.Surface(size)
                area, logical_size, tabs, *_ = self.settings.geometry(size, self.preferences)
                self.assertEqual(area.size, logical_size)

                def pointer(event_type, tab):
                    position = tabs[tab].move(area.x, area.y).center
                    event = pygame.event.Event(event_type, pos=position, button=1)
                    self.settings.handle(event, size, self.preferences)

                def assert_pixel(tab, offset, expected):
                    rect = tabs[tab].move(area.x, area.y)
                    pixel = frame.get_at((rect.left + offset[0], rect.top + offset[1]))
                    self.assertEqual(pixel, pygame.Color(expected))

                pointer(pygame.MOUSEBUTTONDOWN, "Accessibility")
                self.settings.handle(key(pygame.K_TAB), size, self.preferences)
                pointer(pygame.MOUSEMOTION, "Audio")
                self.assertEqual((self.settings.category, self.settings.focus), ("Accessibility", "Controls"))
                self.settings.draw(frame, self.preferences)
                assert_pixel("Accessibility", (18, 10), theme.settings_selected)
                assert_pixel("Accessibility", (10, 24), theme.settings_active_accent)
                assert_pixel("Audio", (18, 10), theme.settings_hover)
                assert_pixel("Audio", (10, 24), theme.settings_hover)
                assert_pixel("Controls", (30, 0), theme.palette.heading_text)
                assert_pixel("Controls", (18, 10), theme.palette.panel)

                self.settings.handle(pygame.event.Event(pygame.WINDOWLEAVE), size, self.preferences)
                self.settings.draw(frame, replace(self.preferences, high_contrast=True))
                assert_pixel("Audio", (18, 10), theme.palette.panel)
                assert_pixel("Controls", (30, 1), theme.strong_focus)

                self.settings.handle(key(pygame.K_RETURN), size, self.preferences)
                self.assertEqual(self.settings.category, "Controls")
                pointer(pygame.MOUSEBUTTONDOWN, "Audio")
                self.settings.draw(frame, self.preferences)
                assert_pixel("Audio", (18, 10), theme.settings_selected)
                assert_pixel("Audio", (30, 0), theme.settings_selected)

    def test_ui_scale_changes_title_and_settings_even_in_constrained_windows(self):
        pygame.font.init()
        self.addCleanup(pygame.font.quit)
        menu = Menu("Test Café", pygame.Surface((200, 100)), app.fit_background, load_theme())
        for size in ((1280, 720), (800, 600), (450, 800)):
            with self.subTest(size=size):
                bounds = pygame.Rect((0, 0), size)
                menu_widths = []
                settings_widths = []
                for percent in (100, 115, 130):
                    preferences = replace(self.preferences, ui_scale=percent)
                    menu.use_preferences(preferences)
                    menu_panel, _ = menu.layout(size, False)
                    settings_panel, *_ = self.settings.geometry(size, preferences)
                    self.assertTrue(bounds.contains(menu_panel))
                    self.assertTrue(bounds.contains(settings_panel))
                    menu_widths.append(menu_panel.width)
                    settings_widths.append(settings_panel.width)
                for widths in (menu_widths, settings_widths):
                    self.assertTrue(widths[0] < widths[1] < widths[2], widths)

    def test_binding_conflict_can_be_cancelled_or_swapped(self):
        pygame.font.init()
        self.addCleanup(pygame.font.quit)
        size = (1280, 720)
        self.settings.select_category("Controls")
        for decision in (pygame.K_ESCAPE, pygame.K_RETURN):
            self.settings.activate("up", self.preferences)
            self.draw_settings(size, self.preferences)
            self.settings.handle(key(pygame.K_DOWN), size, self.preferences)
            if decision == pygame.K_RETURN:
                self.assertIsNone(self.settings.handle(key(decision), size, self.preferences))
                self.assertIsNotNone(self.settings.conflict)
                target, logical_size, *_ = self.settings.geometry(size, self.preferences)
                swap = self.settings.dialog_buttons(logical_size)[0].center
                point = (target.x + round(swap[0] * target.w / logical_size[0]),
                         target.y + round(swap[1] * target.h / logical_size[1]))
                click = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=point)
                self.assertIsNone(self.settings.handle(click, size, self.preferences))
                self.assertIsNotNone(self.settings.conflict)
            self.draw_settings(size, self.preferences)
            result = self.settings.handle(key(decision), size, self.preferences)
            if decision == pygame.K_ESCAPE:
                self.assertIsNone(result)
            else:
                self.assertEqual(result.bindings.pair("up")[0], pygame.K_DOWN)
                self.assertEqual(result.bindings.pair("down")[0], pygame.K_UP)
            self.assertIsNone(self.settings.conflict)

    def test_alternate_can_be_added_cleared_and_cancelled_by_mouse(self):
        size = (640, 960)
        self.settings.select_category("Controls")
        area, logical, _, _, rows, _ = self.settings.geometry(size, self.preferences)

        def click(point, preferences):
            position = (area.x + round(point[0] * area.width / logical[0]),
                        area.y + round(point[1] * area.height / logical[1]))
            event = pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=position, button=1)
            return self.settings.handle(event, size, preferences)

        alternate = self.settings.binding_rects(rows["up"])[1]
        clear, cancel = self.settings.dialog_buttons(logical)
        click(alternate.center, self.preferences)
        self.assertEqual(self.settings.capture, ("up", 1))
        self.assertIsNone(self.settings.handle(key(pygame.K_DELETE), size, self.preferences))
        self.assertIsNone(click(clear.center, self.preferences))
        self.assertEqual(self.settings.capture, ("up", 1))
        self.draw_settings(size, self.preferences)
        click(cancel.center, self.preferences)
        self.assertIsNone(self.settings.capture)
        click(alternate.center, self.preferences)
        self.draw_settings(size, self.preferences)
        changed = self.settings.handle(key(pygame.K_i), size, self.preferences)
        self.assertEqual(changed.bindings.pair("up"), (pygame.K_UP, pygame.K_i))
        click(alternate.center, changed)
        self.draw_settings(size, changed)
        result = click(clear.center, changed)
        self.assertEqual(result.bindings.pair("up"), (pygame.K_UP, None))

    def test_empty_alternate_cannot_take_an_actions_only_key(self):
        size = (1280, 720)
        self.settings.select_category("Controls")
        self.settings.slot = 1
        bindings = self.preferences.bindings.set_key(("up", 1), None).set_key(("down", 1), None)
        preferences = replace(self.preferences, bindings=bindings)
        self.settings.activate("up", preferences)
        self.draw_settings(size, preferences)
        self.assertIsNone(self.settings.handle(key(pygame.K_DOWN), size, preferences))
        self.assertIsNone(self.settings.conflict)
        self.assertIn("needs its key", self.settings.notice)
        self.settings.handle(key(pygame.K_ESCAPE), size, preferences)
        self.assertIsNone(self.settings.capture)

    def test_migrates_existing_bindings_and_persists_both_slots(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "preferences.json"
            path.write_text(f'{{"bindings": {{"up": {pygame.K_w}}}, "frame_rate": 120}}',
                            encoding="utf-8")
            preferences = load_preferences(path, self.preferences)
            self.assertEqual(preferences.bindings.pair("up"), (pygame.K_w, None))
            self.assertEqual(preferences.frame_rate, 120)
            bindings = preferences.bindings.set_key(("up", 1), pygame.K_UP)
            changed = replace(preferences, bindings=bindings)
            save_preferences(path, changed)
            self.assertEqual(load_preferences(path, self.preferences), changed)

    def test_legacy_defaults_gain_wasd_but_explicitly_cleared_slots_stay_empty(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "preferences.json"
            bindings = {"up": [pygame.K_UP, None], "down": [pygame.K_DOWN, None],
                        "left": [pygame.K_LEFT, None], "right": [pygame.K_RIGHT, None]}
            path.write_text(json.dumps({"bindings": bindings}), encoding="utf-8")
            self.assertEqual(load_preferences(path, self.preferences), self.preferences)
            cleared = self.preferences.bindings.set_key(("up", 1), None)
            changed = replace(self.preferences, bindings=cleared)
            save_preferences(path, changed)
            self.assertEqual(load_preferences(path, self.preferences), changed)

    def test_print_screen_is_rejected_and_legacy_custom_bindings_survive(self):
        self.settings.select_category("Controls")
        self.settings.activate("down", self.preferences)
        self.draw_settings((1280, 720), self.preferences)
        self.assertFalse(assignable(pygame.K_PRINTSCREEN))
        self.assertIsNone(self.settings.handle(key(pygame.K_PRINTSCREEN), (1280, 720), self.preferences))
        self.assertIn("reserved", self.settings.notice)
        with TemporaryDirectory() as directory:
            path = Path(directory) / "preferences.json"
            bindings = {"up": [pygame.K_w, None], "down": [pygame.K_PRINTSCREEN, None],
                        "right": [pygame.K_l, None]}
            path.write_text(json.dumps({"bindings": bindings}), encoding="utf-8")
            loaded = load_preferences(path, self.preferences).bindings
            self.assertEqual(loaded.pair("up"), (pygame.K_w, None))
            self.assertEqual(loaded.pair("down"), (pygame.K_DOWN, pygame.K_s))
            self.assertEqual(loaded.pair("right"), (pygame.K_l, None))

    def test_menu_defaults_accept_wasd_navigation_and_adjustment(self):
        pygame.font.init()
        self.addCleanup(pygame.font.quit)
        menu = Menu("Test Café", pygame.Surface((200, 100)), app.fit_background, load_theme())
        size = (1280, 720)
        menu.handle(key(pygame.K_s), size, False)
        self.assertIs(menu.handle(key(pygame.K_RETURN), size, False), Action.SETTINGS)
        menu.handle(key(pygame.K_w), size, False)
        self.assertIs(menu.handle(key(pygame.K_RETURN), size, False), Action.START)
        self.settings.focus = "frame_rate"
        self.assertEqual(self.settings.handle(key(pygame.K_d), size, self.preferences).frame_rate, 120)
        self.assertEqual(self.settings.handle(key(pygame.K_a), size, self.preferences).frame_rate, 30)

    def test_confirm_and_back_bindings_work_with_permanent_fallbacks(self):
        size = (1280, 720)
        self.settings.select_category("Controls")
        self.settings.activate("confirm", self.preferences)
        self.draw_settings(size, self.preferences)
        changed = self.settings.handle(key(pygame.K_f), size, self.preferences)
        self.settings.activate("back", changed)
        self.draw_settings(size, changed)
        changed = self.settings.handle(key(pygame.K_q), size, changed)
        self.assertTrue(changed.bindings.matches("confirm", pygame.K_RETURN))
        self.assertTrue(changed.bindings.matches("back", pygame.K_ESCAPE))
        self.assertIs(self.settings.handle(key(pygame.K_q), size, changed), Command.BACK)

        pygame.font.init()
        self.addCleanup(pygame.font.quit)
        menu = Menu("Test Café", pygame.Surface((200, 100)), app.fit_background, load_theme())
        menu.use_preferences(changed)
        self.assertIs(menu.handle(key(pygame.K_f), size, False), Action.START)
        self.assertIs(menu.handle(key(pygame.K_RETURN), size, False), Action.START)
        self.assertIs(menu.handle(key(pygame.K_q), size, False), Action.QUIT)
        self.assertIs(menu.handle(key(pygame.K_ESCAPE), size, False), Action.QUIT)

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
                    self.assertEqual(application.menu.screen, Screen.SETTINGS)
                    application.draw_frame(size)
                    application.handle(key(pygame.K_ESCAPE), size, 10_202)
                    self.assertEqual(application.menu.screen, Screen.GAME)
            finally:
                pygame.quit()

    def test_fullscreen_uses_the_existing_window_and_restores_the_selected_size(self):
        with TemporaryDirectory() as directory, patch.dict("os.environ", {"SDL_VIDEODRIVER": "dummy"}):
            path = Path(directory) / "preferences.json"
            pygame.display.init()
            pygame.font.init()
            try:
                with (
                    ExitStack() as hook,
                    patch.object(pygame.display, "set_mode", wraps=pygame.display.set_mode) as initialize,
                ):
                    application = app.Application(load_settings(), load_theme(), path, hook)
                    window = application.window
                    initial_size = window.size
                    window.show()
                    self.assertTrue(any(getattr(event, "window", None) is window for event in pygame.event.get()))
                    application.set_display(initial_size, True)
                    self.assertTrue(pygame.display.is_fullscreen())
                    pygame.event.get()
                    application.set_display((800, 450), False)
                    self.assertFalse(pygame.display.is_fullscreen())
                    self.assertEqual(pygame.display.get_surface().get_size(), (800, 450))
                    self.assertTrue(any(getattr(event, "window", None) is window for event in pygame.event.get()))
                    initialize.assert_called_once_with(initial_size, pygame.RESIZABLE | pygame.HIDDEN)
            finally:
                pygame.quit()

    def test_failed_display_and_failed_rollback_use_a_safe_window_without_saving(self):
        with TemporaryDirectory() as directory, patch.dict("os.environ", {"SDL_VIDEODRIVER": "dummy"}):
            path = Path(directory) / "preferences.json"
            saved = replace(self.preferences, fullscreen=True)
            save_preferences(path, saved)
            pygame.display.init()
            pygame.font.init()
            try:
                with ExitStack() as hook:
                    application = app.Application(load_settings(), load_theme(), path, hook)
                    application.open_settings()
                    previous = application.windowed_size
                    with patch.object(
                        application, "set_display", wraps=application.set_display,
                        side_effect=[pygame.error("new mode failed"), pygame.error("old mode failed"), DEFAULT],
                    ) as display:
                        application.apply(replace(application.preferences, fullscreen=False), now=10)
                    self.assertEqual(display.call_args_list, [
                        call(previous, False), call(previous, True),
                        call(application.defaults.window_size, False),
                    ])
                    self.assertFalse(application.preferences.fullscreen)
                    self.assertIsNone(application.preview)
                    self.assertIn("Using Windowed mode", application.settings.notice)
                    self.assertEqual(load_preferences(path, self.preferences), saved)
            finally:
                pygame.quit()

    def test_frame_rate_change_reaches_running_clock_and_is_saved(self):
        with TemporaryDirectory() as directory, patch.dict("os.environ", {"SDL_VIDEODRIVER": "dummy"}):
            path = Path(directory) / "preferences.json"
            pygame.display.init()
            pygame.font.init()
            try:
                with ExitStack() as hook:
                    application = app.Application(load_settings(), load_theme(), path, hook)
                    application.open_settings()
                    application.settings.focus = "frame_rate"
                    events = [[], [key(pygame.K_RIGHT)], [pygame.event.Event(pygame.QUIT)]]
                    with (
                        patch.object(pygame.time, "Clock") as clock,
                        patch.object(pygame.event, "get", side_effect=events),
                    ):
                        application.run()
                    self.assertEqual(clock.return_value.tick.call_args_list, [call(60), call(120)])
                    self.assertEqual(load_preferences(path, self.preferences).frame_rate, 120)
            finally:
                pygame.quit()

    def test_display_dialog_can_focus_revert_with_keyboard(self):
        size = (1280, 720)
        self.settings.handle(key(pygame.K_TAB), size, self.preferences, preview=True)
        self.assertIs(
            self.settings.handle(key(pygame.K_RETURN), size, self.preferences, preview=True),
            Command.REVERT,
        )

    def test_controls_save_error_renders_below_footer_buttons(self):
        pygame.font.init()
        self.addCleanup(pygame.font.quit)
        self.settings.select_category("Controls")
        preferences = replace(self.preferences, text_scale=130)
        for size in ((1280, 720), (640, 960)):
            with self.subTest(size=size):
                target, logical, _, _, _, footer = self.settings.geometry(size, preferences)
                buttons_bottom = max(rect.bottom for rect in footer.values())
                boundary = target.y + round(buttons_bottom * target.height / logical[1]) + 1
                before = pygame.Surface(size)
                self.settings.preferences_saved = True
                self.settings.draw(before, preferences)
                frame = pygame.Surface(size)
                self.settings.preferences_saved = False
                self.settings.draw(frame, preferences)
                upper = pygame.Rect(0, 0, size[0], boundary)
                lower = pygame.Rect(0, boundary, size[0], size[1] - boundary)
                self.assertTrue(pygame.image.tobytes(frame.subsurface(upper), "RGB")
                                == pygame.image.tobytes(before.subsurface(upper), "RGB"))
                self.assertTrue(pygame.image.tobytes(frame.subsurface(lower), "RGB")
                                != pygame.image.tobytes(before.subsurface(lower), "RGB"))

    def test_controls_scroll_to_keyboard_focus_when_more_actions_are_added(self):
        size = (1280, 720)
        actions = MENU_ACTIONS | {"interact": ControlAction("Interact", pygame.K_e)}
        with patch("game.screens.settings_screen.MENU_ACTIONS", actions):
            self.settings.select_category("Controls")
            self.settings.focus = "back"
            self.settings.handle(key(pygame.K_DOWN), size, self.preferences)
            self.assertEqual(self.settings.focus, "interact")
            _, _, _, _, rows, _ = self.settings.geometry(size, self.preferences)
            self.assertIn("interact", rows)
            wheel = pygame.event.Event(pygame.MOUSEWHEEL, y=1)
            self.settings.handle(wheel, size, self.preferences)
            _, _, _, _, rows, _ = self.settings.geometry(size, self.preferences)
            self.assertIn("up", rows)
            self.assertNotIn("interact", rows)
