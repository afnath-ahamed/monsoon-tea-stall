from contextlib import ExitStack
from dataclasses import replace
import json
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

import pygame

from game import app as app_module
from game.app import Application
from game.config import load_settings, load_theme
from game.economy import CERAMIC_CUP, COUNTER_REPAIR, GARDEN_STOOL, MAPLEWOOD_SIGN, MOKA_POT, PAPER_LANTERN
from game.screens.menu import Action, Screen
from game.progress import load_progress
from game.preferences import Preferences, load_preferences


class CafeProgressTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        self.prefs = Path(directory) / "preferences.json"
        self.enterContext(patch.dict("os.environ", {"SDL_VIDEODRIVER": "dummy"}))
        pygame.display.init()
        pygame.font.init()
        self.addCleanup(pygame.quit)
        self.hook = self.enterContext(ExitStack())

    def launch(self):
        app = Application(load_settings(), load_theme(), self.prefs, self.hook)
        app.draw_frame(pygame.display.get_surface().get_size())
        return app

    def test_startup_presents_title_before_showing_window(self):
        for fullscreen in (False, True):
            with self.subTest(fullscreen=fullscreen), ExitStack() as hook:
                settings = replace(load_settings(), fullscreen=fullscreen)
                app = Application(settings, load_theme(), self.prefs, hook)
                window = app.window
                app.window = Mock(wraps=window)
                flip = pygame.display.flip
                presented = []

                def record_flip():
                    presented.append(pygame.display.get_surface().get_at((0, 0)))
                    flip()

                def show():
                    self.assertEqual(len(presented), 1)
                    self.assertNotEqual(presented[0], pygame.Color("black"))
                    self.assertIs(app.menu.screen, Screen.TITLE)
                    window.show()

                app.window.show.side_effect = show
                with (
                    patch.object(pygame.display, "flip", side_effect=record_flip),
                    patch.object(pygame.event, "get", return_value=[pygame.event.Event(pygame.QUIT)]),
                ):
                    app.run()
                self.assertEqual(len(presented), 2)
                app.window.show.assert_called_once()
                self.assertEqual(pygame.display.is_fullscreen(), fullscreen)
                pygame.display.quit()
                pygame.display.init()

    def test_malformed_settings_report_a_launch_error(self):
        path = self.prefs.with_name("settings.toml")
        path.write_text("[game", encoding="utf-8")
        with (
            patch.object(app_module, "load_settings", side_effect=lambda: load_settings(path)),
            patch.object(app_module, "show_launch_error") as notice,
            patch.object(app_module, "Application") as application,
        ):
            app_module.main()
        application.assert_not_called()
        self.assertIn("settings.toml", notice.call_args.args[1])

    def test_invalid_frame_rate_reports_a_launch_error(self):
        path = self.prefs.with_name("settings.toml")
        for expression in ('"fast"', "0", "true", "2000", "59"):
            with self.subTest(expression=expression):
                path.write_text(
                    '[game]\nid = "cafe"\ntitle = "Café"\nwidth = 1280\nheight = 720\n'
                    f'background = "background.png"\n[display]\nframe_rate = {expression}\n',
                    encoding="utf-8",
                )
                with (
                    patch.object(app_module, "load_settings", side_effect=lambda: load_settings(path)),
                    patch.object(app_module, "show_launch_error") as notice,
                    patch.object(app_module, "Application") as application,
                ):
                    app_module.main()
                application.assert_not_called()
                self.assertIn("display.frame_rate", notice.call_args.args[1])

    def test_unavailable_fonts_fall_back_across_title_settings_and_game(self):
        theme = load_theme()
        missing = self.prefs.with_name("missing.ttf")
        corrupt = self.prefs.with_name("corrupt.ttf")
        corrupt.write_bytes(b"not a font")
        theme = replace(theme, typography=replace(theme.typography, font_file=corrupt))
        with patch("game.screens.cafe_preview.TITLE_FONT", missing), self.assertLogs("game.fonts", level="WARNING"):
            app = Application(load_settings(), theme, self.prefs, self.hook)
        self.assertIn("default font", app.menu.notice)
        self.assertIsNone(app.menu.theme.typography.font_file)
        self.assertIsNone(app.game_screen.preview.title_font)
        size = (1280, 720)
        app.draw_frame(size)
        app.open_settings()
        app.draw_frame(size)
        app.new_game(100)
        self.assertEqual(app.draw_frame(size).get_size(), size)

    def test_optional_scene_artwork_falls_back(self):
        load_image = pygame.image.load
        missing = {"cafe-hanging-sign.png", "cafe-scene-background.png",
                   "cafe-leaf-red.png", "cafe-leaf-orange.png"}

        def load_available(path):
            if Path(path).name in missing:
                raise FileNotFoundError(path)
            return load_image(path)

        with patch.object(pygame.image, "load", side_effect=load_available), self.assertLogs("game"):
            app = self.launch()
        app.new_game(0)
        app.game_screen.advance(600)
        self.assertEqual(app.draw_frame((1280, 720)).get_size(), (1280, 720))

    def test_missing_required_scene_artwork_reports_a_launch_error(self):
        load_image = pygame.image.load
        for missing in ("cafe-leaf-canopy.png", "cafe-floor-strip.png", "cafe-stall.png",
                        "cafe-cat-barista.png", "cafe-tip-coin.png"):
            with self.subTest(missing=missing):
                def load_available(path):
                    if Path(path).name == missing:
                        raise pygame.error("Could not decode image")
                    return load_image(path)

                with (
                    patch.object(pygame.image, "load", side_effect=load_available),
                    patch.object(app_module, "preferences_path", return_value=self.prefs),
                    patch.object(app_module, "show_launch_error") as notice,
                ):
                    app_module.main()
                notice.assert_called_once()
                folder = "effects" if missing == "cafe-tip-coin.png" else "scene"
                self.assertIn(f"assets/cafe/{folder}/{missing}", notice.call_args.args[1])

    def test_missing_stool_artwork_uses_a_visible_placeholder(self):
        load_image = pygame.image.load

        def load_without_stool(path):
            if Path(path).name == "cafe-garden-stool.png":
                raise FileNotFoundError(path)
            return load_image(path)

        with (
            patch.object(pygame.image, "load", side_effect=load_without_stool),
            self.assertLogs("game.screens.cafe_preview", level="WARNING"),
        ):
            app = self.launch()
        self.click_menu(app, Action.START, 0)
        game = app.game_screen
        game.economy.balance = GARDEN_STOOL.cost
        before = app.draw_frame((1280, 720))
        preview = game.preview
        sample = preview.garden_stool_rects[0].center
        old_pixel = preview.scene.get_at(sample)
        self.assertTrue(game.economy.buy(GARDEN_STOOL, 0))
        self.assertIs(app.draw_frame((1280, 720)), before)
        self.assertNotEqual(preview.scene.get_at(sample), old_pixel)

    def test_missing_configured_backgrounds_keep_the_cafe_playable(self):
        settings = load_settings()
        theme = load_theme()
        missing = self.prefs.with_name("missing.png")
        corrupt = self.prefs.with_name("corrupt.png")
        corrupt.write_bytes(b"not an image")
        with self.assertLogs("game.app", level="WARNING"):
            app = Application(replace(settings, background=missing, game_background=corrupt),
                              theme, self.prefs, self.hook)
        self.assertIn("fallback", app.menu.notice)
        self.assertEqual(app.menu.image.get_size(), pygame.image.load(settings.background).get_size())
        self.assertEqual(app.game_screen.background.get_size(),
                         pygame.image.load(settings.game_background).get_size())
        app.draw_frame(pygame.display.get_surface().get_size())
        self.click_menu(app, Action.START, 0)
        self.assertEqual(app.menu.screen, Screen.GAME)
        self.assertEqual(app.draw_frame((480, 720)).get_size(), (480, 720))

    def test_repeating_restore_defaults_retries_a_failed_save(self):
        app = self.launch()
        app.open_settings()
        app.settings.select_category("Audio")
        app.commit(replace(app.preferences, master_volume=35))
        with patch("game.preferences.write_json", side_effect=PermissionError), self.assertLogs(
            "game.preferences", level="WARNING"
        ):
            app.apply(app.settings.activate("reset", app.preferences), 100)
        self.assertEqual(app.preferences.master_volume, Preferences().master_volume)
        self.assertFalse(app.settings.preferences_saved)
        self.assertEqual(load_preferences(self.prefs, app.defaults).master_volume, 35)
        app.apply(app.settings.activate("reset", app.preferences), 200)
        self.assertTrue(app.settings.preferences_saved)
        self.assertEqual(load_preferences(self.prefs, app.defaults).master_volume, Preferences().master_volume)

    def click_menu(self, app, action, now):
        size = pygame.display.get_surface().get_size()
        area, buttons = app.menu.layout(size, False)
        rect = next(rect for _, candidate, rect in buttons if candidate is action)
        event = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=rect.move(area.topleft).center)
        return app.handle(event, size, now)

    def test_relaunch_continue_cancel_and_replace(self):
        first = self.launch()
        self.click_menu(first, Action.START, 100)
        self.assertEqual(first.menu.screen, Screen.GAME)
        self.assertEqual(load_progress(first.progress_path).balance, 80)
        economy = first.game_screen.economy
        economy.balance = 20_000
        for upgrade in (COUNTER_REPAIR, MAPLEWOOD_SIGN, PAPER_LANTERN, MOKA_POT, GARDEN_STOOL, GARDEN_STOOL):
            self.assertTrue(economy.buy(upgrade, 100))
        for _ in range(3):
            self.assertTrue(economy.buy(CERAMIC_CUP, 100))
        economy.tip_started = 800
        economy.pending_tip_value = 40
        self.assertFalse(first.handle(pygame.event.Event(pygame.QUIT), (1280, 720), 1100))
        original = first.progress_path.read_bytes()

        second = self.launch()
        size = pygame.display.get_surface().get_size()
        self.click_menu(second, Action.START, 15_000)
        self.assertEqual(second.menu.screen, Screen.CONFIRM_NEW_GAME)
        self.assertEqual(second.menu.focus, 0)
        second.draw_frame(size)
        self.click_menu(second, Action.BACK, 15_100)
        self.assertEqual(second.progress_path.read_bytes(), original)
        second.draw_frame(size)
        self.click_menu(second, Action.CONTINUE, 16_000)
        restored = second.game_screen.economy
        self.assertEqual(restored.balance, economy.balance)
        self.assertEqual(restored.purchased, economy.purchased)
        self.assertEqual(restored.earned_per_sale, 420)
        self.assertEqual(restored.purchased[CERAMIC_CUP], 3)
        self.assertAlmostEqual(restored.tip_chance, 0.27)
        self.assertEqual(restored.tip_value, 55)
        self.assertEqual(restored.pending_tip_value, 40)
        self.assertEqual(restored.next_sale, 17_000)
        self.assertIsNotNone(restored.tip_started)
        second.draw_frame(size)
        scene_area = second.game_screen.scene_area
        preview = second.game_screen.preview
        coin = preview.tip_rect(1000).center
        point = (scene_area.x + round(coin[0] * scene_area.w / preview.scene_area.w),
                 scene_area.y + round(coin[1] * scene_area.h / preview.scene_area.h))
        click = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=point)
        second.handle(click, size, 16_001)
        second.handle(click, size, 16_002)
        saved = load_progress(second.progress_path)
        self.assertFalse(saved.pending_tip)
        self.assertEqual(saved.balance, economy.balance + 40)

        escape = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE)
        second.handle(escape, size, 16_100)
        second.draw_frame(size)
        self.click_menu(second, Action.SAVE_AND_TITLE, 16_100)
        second.draw_frame(size)
        self.click_menu(second, Action.START, 16_100)
        second.draw_frame(size)
        self.click_menu(second, Action.REPLACE_SAVE, 16_100)
        self.assertEqual(second.menu.screen, Screen.GAME)
        fresh = load_progress(second.progress_path)
        self.assertEqual((fresh.balance, fresh.purchases, fresh.pending_tip), (80, {}, None))

    def test_second_close_saves_after_write_access_recovers(self):
        app = self.launch()
        app.new_game(0)
        app.game_screen.economy.balance = 280
        event = pygame.event.Event(pygame.QUIT)
        size = (1280, 720)
        with patch("game.progress.write_json", side_effect=PermissionError), self.assertLogs("game.app"):
            self.assertTrue(app.handle(event, size, 100))
        self.assertEqual(load_progress(app.progress_path).balance, 80)
        app.draw_frame(size)
        self.assertFalse(app.handle(event, size, 200))
        self.assertEqual(load_progress(app.progress_path).balance, 280)

    def test_close_after_failed_retry_requires_a_drawn_warning(self):
        for origin in (Screen.GAME, Screen.PAUSED, Screen.SETTINGS):
            with self.subTest(origin=origin):
                app = self.launch()
                app.new_game(0)
                app.game_screen.economy.balance = 280
                if origin is not Screen.GAME:
                    app.pause_game(100)
                if origin is Screen.SETTINGS:
                    app.open_settings()
                event = pygame.event.Event(pygame.QUIT)
                size = (1280, 720)
                app.draw_frame(size)
                with (
                    patch("game.progress.write_json", side_effect=PermissionError) as write,
                    self.assertLogs("game.app"),
                ):
                    self.assertTrue(app.handle(event, size, 200))
                    self.assertTrue(app.handle(event, size, 200))
                    self.assertEqual(write.call_count, 1)
                    if origin is not Screen.GAME:
                        self.assertIs(app.menu.screen, Screen.PAUSED)
                        self.assertIn("retries the save", app.menu.notice)
                    app.draw_frame(size)
                    self.assertFalse(app.handle(event, size, 300))
                self.assertEqual(write.call_count, 2)
                self.assertEqual(load_progress(app.progress_path).balance, 80)

    def test_resume_cancels_pending_exit_after_failed_save(self):
        app = self.launch()
        app.new_game(0)
        app.game_screen.economy.balance = 280
        app.pause_game(100)
        event = pygame.event.Event(pygame.QUIT)
        size = pygame.display.get_surface().get_size()
        with patch("game.progress.write_json", side_effect=PermissionError), self.assertLogs("game.app"):
            self.assertTrue(app.handle(event, size, 200))
            app.draw_frame(size)
            self.click_menu(app, Action.RESUME, 220)
            self.assertIs(app.menu.screen, Screen.GAME)
            self.assertTrue(app.save_failed)
            app.pause_game(225)
            self.assertEqual(app.menu.notice, "Could not save progress. Retrying during play.")
            self.assertTrue(app.handle(event, size, 230))
        self.assertEqual(load_progress(app.progress_path).balance, 80)
        app.draw_frame(size)
        self.assertFalse(app.handle(event, size, 240))
        self.assertEqual(load_progress(app.progress_path).balance, 280)

    def test_old_save_keeps_its_twenty_yen_coin_and_unlocks_current_bonus(self):
        path = self.prefs.with_name("cafe-save.json")
        path.write_text(json.dumps({
            "version": 1, "balance": 300, "purchases": {"moka_pot": 1},
            "until_sale": 1000, "pending_tip": True,
        }), encoding="utf-8")
        app = self.launch()
        self.click_menu(app, Action.CONTINUE, 1000)
        economy = app.game_screen.economy
        self.assertEqual(economy.tip_value, 40)
        self.assertTrue(economy.collect_tip(1000))
        self.assertEqual(economy.balance, 320)

    def test_corrupt_save_requires_confirmation_and_failed_replace_preserves_it(self):
        path = self.prefs.with_name("cafe-save.json")
        path.write_text("{broken", encoding="utf-8")
        app = self.launch()
        self.assertFalse(app.menu.has_progress)
        self.assertIn("Could not load", app.menu.notice)
        self.click_menu(app, Action.START, 100)
        self.assertEqual(app.menu.screen, Screen.CONFIRM_NEW_GAME)
        app.draw_frame(pygame.display.get_surface().get_size())
        with patch("game.progress.write_json", side_effect=PermissionError), self.assertLogs("game.app"):
            self.click_menu(app, Action.REPLACE_SAVE, 100)
        self.assertEqual(app.menu.screen, Screen.TITLE)
        self.assertEqual(path.read_text(encoding="utf-8"), "{broken")

    def test_buffered_enter_cannot_keep_a_display_preview_before_it_draws(self):
        app = self.launch()
        app.open_settings()
        size = pygame.display.get_surface().get_size()
        app.draw_frame(size)
        enter = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN)
        app.handle(enter, size, 100)
        self.assertIsNotNone(app.preview)
        app.handle(enter, size, 100)
        self.assertIsNotNone(app.preview)
        self.assertFalse(app.preferences.fullscreen)
        self.assertFalse(self.prefs.exists())
        app.draw_frame(pygame.display.get_surface().get_size())
        app.handle(enter, size, 200)
        self.assertIsNone(app.preview)
        self.assertTrue(load_preferences(self.prefs, app.defaults).fullscreen)

    def test_rapid_new_game_clicks_cannot_replace_the_save(self):
        app = self.launch()
        app.new_game(0)
        app.game_screen.economy.balance = 1000
        self.assertTrue(app.save_progress(100))
        original = app.progress_path.read_bytes()
        app.menu.show(Screen.TITLE)
        size = pygame.display.get_surface().get_size()
        app.draw_frame(size)
        area, buttons = app.menu.layout(size, False)
        row = next(rect for _, action, rect in buttons if action is Action.START)
        click = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=row.move(area.topleft).center)
        app.handle(click, size, 200)
        self.assertEqual(app.menu.screen, Screen.CONFIRM_NEW_GAME)
        self.click_menu(app, Action.REPLACE_SAVE, 200)
        app.handle(click, size, 200)
        self.assertEqual(app.menu.screen, Screen.CONFIRM_NEW_GAME)
        self.assertEqual(app.progress_path.read_bytes(), original)

        app.draw_frame(size)
        app.handle(click, size, 210)
        self.assertEqual(app.progress_path.read_bytes(), original)
        app.menu.show(Screen.TITLE)
        app.draw_frame(size)
        app.handle(click, size, 300)
        app.draw_frame(size)
        self.click_menu(app, Action.REPLACE_SAVE, 310)
        self.assertEqual(load_progress(app.progress_path).balance, 80)

    def test_live_sale_and_purchase_are_saved_before_exit(self):
        app = self.launch()
        size = pygame.display.get_surface().get_size()
        self.click_menu(app, Action.START, 0)
        game = app.game_screen
        game.economy.balance = 140
        observed = []

        def events():
            if not observed:
                observed.append(None)
                return []
            self.assertEqual(load_progress(app.progress_path).balance, 150)
            area = game.content_area
            row = game.preview.upgrade_row(0)
            point = (area.x + round(row.centerx * area.w / game.preview.size[0]),
                     area.y + round(row.centery * area.h / game.preview.size[1]))
            app.handle(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=point), size, 2100)
            saved = load_progress(app.progress_path)
            self.assertEqual(saved.balance, 0)
            self.assertEqual(saved.purchases, {COUNTER_REPAIR: 1})
            return [pygame.event.Event(pygame.QUIT)]

        with patch.object(pygame.event, "get", side_effect=events), patch.object(
            pygame.time, "get_ticks", return_value=2100
        ):
            app.run()

    def test_cup_row_reveals_after_repair_and_stays_visible_on_continue(self):
        app = self.launch()
        size = pygame.display.get_surface().get_size()
        self.click_menu(app, Action.START, 0)
        game = app.game_screen
        game.economy.balance = 500
        cup_row = game.preview.upgrade_row(5)
        sample = (cup_row.right - 10, cup_row.centery)

        def click_row(index):
            app.draw_frame(size)
            area = game.content_area
            row = game.preview.upgrade_row(index)
            point = (area.x + round(row.centerx * area.w / game.preview.size[0]),
                     area.y + round(row.centery * area.h / game.preview.size[1]))
            app.handle(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=point), size, 100)

        app.draw_frame(size)
        self.assertEqual(game.preview.layer.get_at(sample).a, 0)
        click_row(5)
        self.assertEqual(game.economy.balance, 500)
        click_row(0)
        app.draw_frame(size)
        self.assertEqual(game.preview.layer.get_at(sample).a, 255)
        self.assertEqual([upgrade.cost for _, upgrade in game.economy.visible_upgrades()],
                         [150, 300, 500, 750, 1200, 7000])
        click_row(1)
        self.assertEqual(game.economy.purchased[CERAMIC_CUP], 1)
        self.assertEqual(game.economy.balance, 50)

        resumed = self.launch()
        self.click_menu(resumed, Action.CONTINUE, 1000)
        resumed.draw_frame(size)
        self.assertEqual(resumed.game_screen.preview.layer.get_at(sample).a, 255)
        self.assertEqual(resumed.game_screen.economy.visible_upgrades()[1][1], CERAMIC_CUP)

    def test_clicks_before_redraw_use_the_last_drawn_upgrade_order(self):
        app = self.launch()
        size = pygame.display.get_surface().get_size()
        self.click_menu(app, Action.START, 0)
        game = app.game_screen
        game.economy.balance = 1000
        app.draw_frame(size)
        area = game.content_area

        def click(index):
            row = game.preview.upgrade_row(index)
            point = (area.x + round(row.centerx * area.w / game.preview.size[0]),
                     area.y + round(row.centery * area.h / game.preview.size[1]))
            app.handle(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=point), size, 100)

        click(0)
        click(1)
        click(1)
        self.assertEqual(game.economy.purchased, {COUNTER_REPAIR: 1, MAPLEWOOD_SIGN: 1})
        self.assertEqual(game.economy.balance, 350)
        app.draw_frame(size)
        click(1)
        self.assertEqual(game.economy.purchased[CERAMIC_CUP], 1)
        self.assertEqual(game.economy.balance, 50)

    def test_resize_clicks_wait_for_the_new_upgrade_layout(self):
        app = self.launch()
        app.new_game(0)
        game = app.game_screen
        game.economy.balance = 1000
        old_size, new_size = (1280, 720), (1280, 570)
        point = (452, 288)
        click = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=point)
        app.draw_frame(old_size)
        old_row = game.upgrade_at(point, game.content_area, game.drawn_upgrades)
        self.assertIs(game.drawn_upgrades[old_row][1], COUNTER_REPAIR)

        app.handle(click, new_size, 100)
        self.assertEqual(game.economy.purchased, {})
        self.assertEqual(game.economy.balance, 1000)

        app.draw_frame(new_size)
        app.handle(click, new_size, 110)
        self.assertEqual(game.economy.purchased, {MAPLEWOOD_SIGN: 1})
        self.assertEqual(game.economy.balance, 500)

    def test_tip_clicks_match_the_drawn_coin_and_only_pay_once(self):
        app = self.launch()
        size = pygame.display.get_surface().get_size()
        self.click_menu(app, Action.START, 0)
        game = app.game_screen
        game.economy.random = Random(1)
        game.economy.balance = 150
        app.draw_frame(size)
        preview = game.preview

        def click(point, area, logical_size, now):
            pixel = (area.x + round(point[0] * area.w / logical_size[0]),
                     area.y + round(point[1] * area.h / logical_size[1]))
            return game.click(pixel, size, 100, now)

        self.assertEqual(click(preview.upgrade_row(0).center, game.content_area, preview.size, 2000), "purchase")
        self.assertEqual(game.economy.tip_started, 2000)
        scene_size = preview.scene_area.size
        self.assertIsNone(click(preview.tip_rect(0).center, game.scene_area, scene_size, 2000))
        self.assertEqual(game.economy.balance, 10)

        game.advance(2520)
        app.draw_frame(size)
        drawn = preview.tip_rect(520)
        point = (drawn.centerx, drawn.centery - 14)
        self.assertGreater(preview.tip_coin.get_at((point[0] - drawn.x, point[1] - drawn.y)).a, 0)
        self.assertFalse(preview.tip_rect(553).inflate(10, 10).collidepoint(point))
        self.assertEqual(click(point, game.scene_area, scene_size, 2553), "tip")
        self.assertIsNone(click(point, game.scene_area, scene_size, 2553))
        self.assertEqual(game.economy.balance, 30)

    def test_render_reuses_surfaces_until_geometry_changes(self):
        app = self.launch()
        self.click_menu(app, Action.START, 0)
        size = (1280, 720)
        frame = app.draw_frame(size)
        game = app.game_screen
        scene = game.scaled_scene
        target = game.upgrade_target
        original = pygame.image.tobytes(frame.subsurface(target), "RGBA")
        game.refresh_upgrades(app.preferences.text_scale, None, app.preferences.high_contrast)
        self.assertEqual(pygame.image.tobytes(frame.subsurface(target), "RGBA"), original)
        game.economy.balance += 10
        self.assertIs(app.draw_frame(size), frame)
        self.assertIs(game.scaled_scene, scene)
        app.pause_game(100)
        self.assertIsNot(app.draw_frame(size), frame)
        app.resume_game(200)
        resized = app.draw_frame((480, 720))
        self.assertEqual(resized.get_size(), (480, 720))
        self.assertIsNot(game.scaled_scene, scene)

    def test_upgrade_hover_tracks_visible_rows_and_clears_on_window_leave(self):
        app = self.launch()
        self.click_menu(app, Action.START, 0)
        game = app.game_screen
        game.economy.balance = 150
        for size in ((1280, 720), (480, 720)):
            app.draw_frame(size)
            area = game.content_area
            preview = game.preview
            for index, expected in ((0, preview.theme.settings_active_accent),
                                    (1, preview.theme.palette.panel_border), (5, None)):
                row = preview.upgrade_row(index)
                point = (area.x + round(row.centerx * area.w / preview.size[0]),
                         area.y + round(row.centery * area.h / preview.size[1]))
                app.handle(pygame.event.Event(pygame.MOUSEMOTION, pos=point), size, 100)
                app.draw_frame(size)
                sample = (row.right - 2, row.centery)
                if expected is None:
                    self.assertEqual(preview.layer.get_at(sample).a, 0)
                else:
                    self.assertEqual(preview.layer.get_at(sample), pygame.Color(expected))
                app.handle(pygame.event.Event(pygame.WINDOWLEAVE), size, 100)
                app.draw_frame(size)
                if expected is not None:
                    self.assertNotEqual(preview.layer.get_at(sample), pygame.Color(expected))
        self.assertEqual(game.economy.balance, 150)

    def test_binding_cancel_does_not_pass_queued_escape_to_settings(self):
        app = self.launch()
        app.open_settings()
        app.settings.select_category("Controls")
        app.settings.focus = "up"
        size = pygame.display.get_surface().get_size()
        enter = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN)
        escape = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE)
        app.draw_frame(size)
        app.handle(enter, size, 100)
        self.assertIsNotNone(app.settings.capture)
        app.draw_frame(size)

        app.handle(escape, size, 200)
        self.assertIsNone(app.settings.capture)
        app.handle(escape, size, 200)
        self.assertIs(app.menu.screen, Screen.SETTINGS)
        app.draw_frame(size)
        app.handle(escape, size, 210)
        self.assertIs(app.menu.screen, Screen.TITLE)

    def test_pause_menu_reuses_scene_until_resize_or_resume(self):
        app = self.launch()
        app.new_game(0)
        app.pause_game(100)
        size = (1280, 720)
        game = app.game_screen
        with patch.object(game, "draw", wraps=game.draw) as draw:
            original = app.draw_frame(size)
            area, _ = app.menu.layout(size, app.preferences.fullscreen)
            self.assertEqual(app.pause_background.get_size(), area.size)
            pixels = pygame.image.tobytes(original, "RGB")
            app.menu.focus = 1
            self.assertIs(app.draw_frame(size), original)
            self.assertNotEqual(pygame.image.tobytes(original, "RGB"), pixels)
            app.menu.focus = 0
            app.draw_frame(size)
            self.assertEqual(pygame.image.tobytes(original, "RGB"), pixels)
            self.assertEqual(draw.call_count, 1)
            self.assertEqual(app.draw_frame((960, 540)).get_size(), (960, 540))
            app.resume_game(150)
            app.pause_game(200)
            app.draw_frame((960, 540))
            self.assertEqual(draw.call_count, 3)

    def test_resume_click_cannot_buy_upgrade_before_the_cafe_redraws(self):
        app = self.launch()
        app.new_game(0)
        size = (1280, 720)
        game = app.game_screen
        game.economy.balance = 150
        app.draw_frame(size)
        app.pause_game(100)
        app.draw_frame(size)
        area, buttons = app.menu.layout(size, False)
        resume = next(rect.move(area.topleft) for _, action, rect in buttons if action is Action.RESUME)
        repair = game.scale_area(game.preview.upgrade_row(0), game.content_area)
        overlap = resume.clip(repair)
        self.assertTrue(overlap.width and overlap.height)
        click = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=overlap.center)

        app.handle(click, size, 500)
        self.assertEqual(app.menu.screen, Screen.GAME)
        app.handle(click, size, 500)
        self.assertEqual(game.economy.balance, 150)
        self.assertNotIn(COUNTER_REPAIR, game.economy.purchased)
        app.draw_frame(size)
        app.handle(click, size, 510)
        self.assertEqual(game.economy.balance, 0)
        self.assertEqual(game.economy.purchased[COUNTER_REPAIR], 1)

    def test_pause_settings_resume_and_save_retry(self):
        app = self.launch()
        size = pygame.display.get_surface().get_size()
        self.click_menu(app, Action.START, 0)
        economy = app.game_screen.economy
        app.draw_frame(size)
        position = app.pause_button_rect(size).center
        app.handle(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=position), size, 1000)
        self.assertEqual(app.menu.screen, Screen.PAUSED)
        self.click_menu(app, Action.SAVE_AND_TITLE, 1000)
        self.assertEqual(app.menu.screen, Screen.PAUSED)
        app.draw_frame(size)
        self.click_menu(app, Action.SETTINGS, 1500)
        self.assertEqual(app.menu.screen, Screen.SETTINGS)
        escape = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE)
        app.handle(escape, size, 1500)
        self.assertEqual(app.menu.screen, Screen.SETTINGS)
        app.draw_frame(size)
        app.handle(escape, size, 20_000)
        self.assertEqual(app.menu.screen, Screen.PAUSED)
        self.assertEqual(app.game_time(20_000), 1000)
        app.handle(escape, size, 20_000)
        self.assertEqual(app.menu.screen, Screen.PAUSED)
        app.draw_frame(size)
        app.handle(escape, size, 21_000)
        self.assertEqual(app.menu.screen, Screen.GAME)
        app.draw_frame(size)
        app.game_screen.advance(app.game_time(21_999))
        self.assertIsNone(economy.last_sale)
        app.handle(escape, size, 22_000)
        self.assertEqual(economy.balance, 90)
        app.draw_frame(size)
        with patch("game.progress.write_json", side_effect=PermissionError), self.assertLogs("game.app"):
            self.click_menu(app, Action.SAVE_AND_TITLE, 45_000)
        self.assertEqual(app.menu.screen, Screen.PAUSED)
        self.assertIn("retry", app.menu.notice)
        self.click_menu(app, Action.SAVE_AND_TITLE, 50_000)
        self.assertEqual(app.menu.screen, Screen.TITLE)
        saved = load_progress(app.progress_path)
        self.assertEqual((saved.balance, saved.until_sale), (90, 2000))
        app.draw_frame(size)
        self.click_menu(app, Action.CONTINUE, 51_000)
        self.assertEqual(app.game_screen.economy.next_sale, 53_000)

    def test_save_and_title_click_cannot_open_settings_before_redraw(self):
        app = self.launch()
        size = pygame.display.get_surface().get_size()
        app.new_game(0)
        app.pause_game(100)
        app.draw_frame(size)
        area, buttons = app.menu.layout(size, False)
        button = next(rect for _, action, rect in buttons if action is Action.SAVE_AND_TITLE)
        click = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=button.move(area.topleft).center)

        app.handle(click, size, 100)
        self.assertIs(app.menu.screen, Screen.TITLE)
        app.handle(click, size, 100)
        self.assertIs(app.menu.screen, Screen.TITLE)
        app.draw_frame(size)
        self.click_menu(app, Action.SETTINGS, 110)
        self.assertIs(app.menu.screen, Screen.SETTINGS)
