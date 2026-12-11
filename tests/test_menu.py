from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import pygame

from game import app
from game.config import PROJECT_ROOT, load_theme
from game.screens.game_screen import PANEL_BORDER, PANEL_EDGE, panel_geometry
from game.screens.menu import Action, Menu, Screen
from game.preferences import Preferences, load_preferences, save_preferences


def key(key_code):
    return pygame.event.Event(pygame.KEYDOWN, key=key_code)


class MenuTests(unittest.TestCase):
    def setUp(self):
        pygame.font.init()
        self.addCleanup(pygame.font.quit)
        image = pygame.Surface((200, 100))
        self.menu = Menu("Test Café", image, app.fit_background, load_theme())

    def test_keyboard_wraps_and_activates_selection(self):
        size = (1280, 720)
        self.menu.handle(key(pygame.K_UP), size, False)
        self.assertEqual(self.menu.handle(key(pygame.K_RETURN), size, False), Action.QUIT)
        self.menu.handle(key(pygame.K_DOWN), size, False)
        self.assertEqual(self.menu.handle(key(pygame.K_RETURN), size, False), Action.START)
        self.menu.show(Screen.GAME)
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
            defaults = Preferences()
            self.assertFalse(load_preferences(path, defaults).fullscreen)
            save_preferences(path, Preferences(fullscreen=True, frame_rate=120, ui_scale=115))
            self.assertEqual(load_preferences(path, defaults), Preferences(fullscreen=True, frame_rate=120, ui_scale=115))
            path.write_text('{"fullscreen": true}', encoding="utf-8")
            self.assertEqual(load_preferences(path, defaults), Preferences(fullscreen=True))
            path.write_text('{"fullscreen": "yes"}', encoding="utf-8")
            self.assertFalse(load_preferences(path, defaults).fullscreen)
            path.write_text("{", encoding="utf-8")
            self.assertEqual(load_preferences(path, defaults), defaults)

    def test_theme_overrides_change_rendered_colors_and_clickable_layout(self):
        size = (1280, 720)
        _, default_buttons = self.menu.layout(size, False)
        default_font_height = self.menu.button_font.get_height()
        with TemporaryDirectory() as directory:
            path = Path(directory) / "theme.toml"
            text = (PROJECT_ROOT / "theme.toml").read_text(encoding="utf-8")
            text = text.replace('primary_button = "#efb16a"', 'primary_button = "#146c63"')
            text = text.replace('focus_border = "#a66238"', 'focus_border = "#0066ff"')
            text = text.replace("button_size = 32", "button_size = 38")
            text = text.replace("button_gap = 14", "button_gap = 26")
            path.write_text(text, encoding="utf-8")
            menu = Menu("Test Café", self.menu.image, app.fit_background, load_theme(path))

        area, buttons = menu.layout(size, False)
        first = buttons[0][2].move(area.topleft)
        second = buttons[1][2].move(area.topleft)
        frame = menu.draw(size, False)
        self.assertEqual(frame.get_at((first.left + 12, first.centery)), pygame.Color("#146c63"))
        self.assertEqual(frame.get_at((first.left, first.centery)), pygame.Color("#0066ff"))
        self.assertGreater(menu.button_font.get_height(), default_font_height)
        self.assertGreater(buttons[1][2].y, default_buttons[1][2].y)
        event = pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=second.center, button=1)
        self.assertEqual(menu.handle(event, size, False), Action.SETTINGS)

    def test_compact_title_preserves_all_buttons_when_continue_appears(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "theme.toml"
            text = (PROJECT_ROOT / "theme.toml").read_text(encoding="utf-8")
            path.write_text(text.replace("title_height = 430", "title_height = 350"), encoding="utf-8")
            self.menu.theme = load_theme(path)
        self.menu.has_progress = True
        for size in ((1280, 720), (320, 700), (1800, 310)):
            with self.subTest(size=size):
                area, buttons = self.menu.layout(size, False)
                self.assertEqual([action for _, action, _ in buttons],
                                 [Action.CONTINUE, Action.START, Action.SETTINGS, Action.QUIT])
                for _, action, rect in buttons:
                    screen_rect = rect.move(area.topleft)
                    self.assertTrue(area.contains(screen_rect))
                    self.assertTrue(pygame.Rect((0, 0), size).contains(screen_rect))
                    click = pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=screen_rect.center, button=1)
                    self.assertIs(self.menu.handle(click, size, False), action)
                self.assertEqual(self.menu.draw(size, False).get_size(), size)

    def test_compact_dialogs_draw_save_warnings_below_buttons(self):
        theme = self.menu.theme
        layout = theme.layout
        height = layout.button_top + 3 * layout.button_height + 2 * layout.button_gap
        self.menu.theme = replace(theme, layout=replace(layout, title_height=height, button_width=layout.panel_width))
        self.menu.use_preferences(Preferences(text_scale=130))
        for screen in (Screen.PAUSED, Screen.CONFIRM_NEW_GAME):
            with self.subTest(screen=screen):
                self.menu.show(screen)
                self.menu.notice = "Save failed. Closing again retries the save, then exits."
                size = (1280, 720)
                area, buttons = self.menu.layout(size, False)
                footer_top = area.y + buttons[-1][2].bottom
                footer = pygame.Rect(area.x, footer_top, area.width, area.bottom - footer_top)
                with_warning = self.menu.draw(size, False).subsurface(footer).copy()
                draw_text = self.menu.draw_scaled_text

                def draw_without_warning(surface, text, *args):
                    if text not in (self.menu.notice, "New Game will erase your saved café progress."):
                        draw_text(surface, text, *args)

                with patch.object(self.menu, "draw_scaled_text", side_effect=draw_without_warning):
                    without_warning = self.menu.draw(size, False).subsurface(footer)
                self.assertNotEqual(pygame.image.tobytes(with_warning, "RGB"),
                                    pygame.image.tobytes(without_warning, "RGB"))

    def test_invalid_theme_values_report_the_field_on_startup(self):
        original = (PROJECT_ROOT / "theme.toml").read_text(encoding="utf-8")
        with TemporaryDirectory() as directory:
            path = Path(directory) / "theme.toml"
            for field, value, expected in (
                ("heading_text", '"not-a-color"', "palette.heading_text"),
                ("hover", '"not-a-color"', "settings_screen.hover"),
                ("button_radius", "1.5", "layout.button_radius"),
                ("button_top", "-20", "layout.button_top"),
                ("max_scale", "nan", "layout.max_scale"),
            ):
                with self.subTest(field=field):
                    lines = original.splitlines()
                    index = next(i for i, line in enumerate(lines) if line.startswith(f"{field} ="))
                    lines[index] = f"{field} = {value}"
                    path.write_text("\n".join(lines), encoding="utf-8")
                    with (
                        patch.object(app, "load_theme", side_effect=lambda: load_theme(path)),
                        patch.object(app, "show_launch_error") as notice,
                        patch.object(app, "Application") as application,
                    ):
                        app.main()
                    application.assert_not_called()
                    self.assertIn("theme.toml", notice.call_args.args[1])
                    self.assertIn(expected, notice.call_args.args[1])

    def test_startup_and_screen_switching_with_display_change(self):
        frames = []
        original_draw = app.Application.draw_frame
        settings = app.load_settings()
        click = pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=(0, 0), button=1)

        def record(application, size):
            preview = application.preview
            frames.append((application.menu.screen, bool(preview), application.preferences.fullscreen))
            self.assertEqual(pygame.display.get_caption()[0], settings.title)
            frame = original_draw(application, size)
            if application.menu.screen is Screen.GAME:
                image = pygame.image.load(settings.game_background).convert()
                self.assertEqual(frame.get_at((0, 0)), app.fit_background(image, size).get_at((0, 0)))
                panel, scale = panel_geometry(size)
                self.assertEqual(frame.get_at(panel.midtop), pygame.Color(PANEL_EDGE))
                shadow_edge = (panel.right + round(15 * scale) - 1, panel.centery)
                self.assertEqual(frame.get_at(shadow_edge), pygame.Color(PANEL_EDGE))
                border = max(1, round(PANEL_BORDER * scale))
                inner = panel.inflate(-2 * border, -2 * border)
                paper = app.fit_background(application.game_screen.leaf_pattern, inner.size)
                preview = application.game_screen.preview
                gap = (round(494 * inner.width / preview.size[0]), inner.height // 2)
                self.assertEqual(frame.get_at((inner.x + gap[0], inner.y + gap[1])), paper.get_at(gap))
                art_x, art_y = preview.scene_rect.center
                art = (round(art_x * inner.width / preview.size[0]), round(art_y * inner.height / preview.size[1]))
                self.assertNotEqual(frame.get_at((inner.x + art[0], inner.y + art[1])), paper.get_at(art))
                area, buttons = application.menu.layout(size, application.preferences.fullscreen)
                click.pos = buttons[0][2].move(area.topleft).center
            return frame

        enter = key(pygame.K_RETURN)
        escape = key(pygame.K_ESCAPE)
        right = key(pygame.K_RIGHT)
        down = key(pygame.K_DOWN)
        events = [[], [down, enter], [right], [escape], [right], [enter],
                  [escape], [enter], [click], [escape], [down, down, enter], [escape]]
        with TemporaryDirectory() as directory:
            preference_file = Path(directory) / "preferences.json"
            with (
                patch.dict("os.environ", {"SDL_VIDEODRIVER": "dummy"}),
                patch.object(app, "preferences_path", return_value=preference_file),
                patch.object(pygame.event, "get", side_effect=events),
                patch.object(app.Application, "draw_frame", record),
            ):
                app.main()
            self.assertTrue(preference_file.is_file())
            self.assertTrue(load_preferences(preference_file, Preferences()).fullscreen)
        self.assertEqual(frames, [
            (Screen.TITLE, False, False), (Screen.SETTINGS, False, False),
            (Screen.SETTINGS, True, False), (Screen.SETTINGS, False, False),
            (Screen.SETTINGS, True, False), (Screen.SETTINGS, False, True),
            (Screen.TITLE, False, True), (Screen.GAME, False, True),
            (Screen.GAME, False, True), (Screen.PAUSED, False, True), (Screen.TITLE, False, True),
        ])
