from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import pygame

from game.audio import CafeAudio
from game.config import load_theme
from game.preferences import Preferences, load_preferences, save_preferences
from game.screens.settings_screen import SettingsScreen


class AudioTests(unittest.TestCase):
    def test_playback_playlist_scene_transitions_and_live_volume(self):
        defaults = Preferences()
        with patch.dict("os.environ", {"SDL_AUDIODRIVER": "dummy"}):
            self.addCleanup(pygame.mixer.quit)
            audio = CafeAudio(defaults)
            self.assertTrue(audio.available)
            audio.update("title")
            self.assertEqual(audio.track_index, 0)
            self.assertTrue(pygame.mixer.music.get_busy())
            for scene in ("game", "paused", "game"):
                audio.update(scene)
                self.assertTrue(audio.ambience.get_busy())
                self.assertEqual(audio.track_index, 0)
            audio.update("paused")
            self.assertAlmostEqual(audio.forest.get_volume(), .14, delta=.01)
            for name in ("menu", "purchase", "tip"):
                audio.play_effect(name)
                self.assertGreater(audio.effects[name].get_num_channels(), 0)
            audio.set_volumes(replace(defaults, master_volume=0))
            self.assertEqual(pygame.mixer.music.get_volume(), 0)
            self.assertEqual(audio.forest.get_volume(), 0)
            for expected in (1, 0):
                pygame.mixer.music.stop()
                audio.update("paused")
                self.assertEqual(audio.track_index, expected)
                self.assertTrue(pygame.mixer.music.get_busy())
                self.assertEqual(pygame.mixer.music.get_volume(), 0)
            audio.update("title")
            self.assertEqual(audio.track_index, 0)

    def test_fade_in_preserves_mute_and_pause_gain(self):
        defaults = Preferences()
        with patch.dict("os.environ", {"SDL_AUDIODRIVER": "dummy"}):
            self.addCleanup(pygame.mixer.quit)
            audio = CafeAudio(replace(defaults, ambience_volume=0))
            audio.update("game")
            pygame.time.wait(400)
            self.assertTrue(audio.ambience.get_busy())
            self.assertEqual(audio.ambience.get_volume() * audio.forest.get_volume(), 0)

            audio.update("title")
            audio.update("game")
            audio.update("paused")
            audio.set_volumes(defaults)
            pygame.time.wait(400)
            self.assertTrue(audio.ambience.get_busy())
            self.assertAlmostEqual(audio.ambience.get_volume() * audio.forest.get_volume(), .14, delta=.01)
            audio.update("game")
            self.assertAlmostEqual(audio.ambience.get_volume() * audio.forest.get_volume(), .4, delta=.01)

    def test_volume_changes_preserve_pause_gain_during_fade_out(self):
        defaults = Preferences()
        with patch.dict("os.environ", {"SDL_AUDIODRIVER": "dummy"}):
            self.addCleanup(pygame.mixer.quit)
            audio = CafeAudio(defaults)
            audio.update("game")
            audio.update("paused")
            paused_gain = audio.forest.get_volume()
            audio.update("title")
            audio.set_volumes(replace(defaults, music_volume=60))
            self.assertEqual(audio.forest.get_volume(), paused_gain)
            audio.set_volumes(replace(defaults, master_volume=40))
            self.assertAlmostEqual(audio.forest.get_volume(), .07, delta=.01)
            audio.set_volumes(replace(defaults, ambience_volume=0))
            self.assertEqual(audio.forest.get_volume(), 0)
            audio.set_volumes(defaults)
            audio.update("game")
            self.assertAlmostEqual(audio.forest.get_volume(), .4, delta=.01)

    def test_missing_sound_keeps_other_audio_playing(self):
        load = pygame.mixer.Sound
        for missing in ("tip.ogg", "forest.ogg"):
            with self.subTest(missing=missing), patch.dict("os.environ", {"SDL_AUDIODRIVER": "dummy"}):
                def load_available(path):
                    if path.name == missing:
                        raise FileNotFoundError(path)
                    return load(path)

                try:
                    with patch.object(pygame.mixer, "Sound", side_effect=load_available), self.assertLogs("game.audio"):
                        audio = CafeAudio(Preferences())
                    audio.update("game")
                    self.assertTrue(pygame.mixer.music.get_busy())
                    self.assertEqual(audio.ambience.get_busy(), missing != "forest.ogg")
                    audio.play_effect("tip")
                    self.assertEqual("tip" in audio.effects, missing != "tip.ogg")
                    audio.play_effect("menu")
                    self.assertGreater(audio.effects["menu"].get_num_channels(), 0)
                finally:
                    pygame.mixer.quit()

    def test_unavailable_audio_allows_silent_operation(self):
        with patch.object(pygame.mixer, "init", side_effect=pygame.error("No device")):
            audio = CafeAudio(Preferences())
        self.assertFalse(audio.available)
        audio.update("game")
        audio.play_effect("purchase")
        audio.set_volumes(Preferences())

    def test_audio_settings_round_trip_and_reset(self):
        defaults = Preferences()
        screen = SettingsScreen(load_theme(), defaults, ())
        screen.select_category("Audio")
        updated = replace(defaults, master_volume=0, frame_rate=30)
        updated = screen.activate("mute_all_sound", updated)
        self.assertTrue(updated.mute_all_sound)
        self.assertEqual(screen.activate("master_volume", updated, -1).master_volume, 0)
        for name in ("master_volume", "music_volume", "ambience_volume", "effects_volume"):
            updated = screen.activate(name, updated)
        with TemporaryDirectory() as folder:
            path = Path(folder) / "preferences.json"
            save_preferences(path, updated)
            self.assertEqual(load_preferences(path, defaults), updated)
        self.assertEqual(screen.reset(updated), replace(defaults, frame_rate=30))

    def test_music_failure_leaves_other_volume_controls_enabled(self):
        defaults = Preferences()
        settings = SettingsScreen(load_theme(), defaults, ())
        settings.select_category("Audio")
        settings.music_available = False
        self.assertEqual([option.enabled for option in settings.options(defaults)],
                         [True, True, False, True, True])
        self.assertIsNone(settings.activate("music_volume", defaults))
        self.assertNotEqual(settings.activate("ambience_volume", defaults), defaults)
        settings.ambience_available = False
        settings.effects_available = False
        self.assertEqual([option.enabled for option in settings.options(defaults)],
                         [True, False, False, False, False])
        self.assertIsNone(settings.activate("effects_volume", defaults))

    def test_global_mute_silences_all_channels_and_restores_levels(self):
        preferences = Preferences()
        with patch.dict("os.environ", {"SDL_AUDIODRIVER": "dummy"}):
            self.addCleanup(pygame.mixer.quit)
            audio = CafeAudio(preferences)
            audio.update("game")
            audio.play_effect("tip")
            self.assertGreater(audio.effects["tip"].get_num_channels(), 0)
            audio.set_volumes(replace(preferences, mute_all_sound=True))
            self.assertEqual(audio.effects["tip"].get_num_channels(), 0)
            audio.play_effect("purchase")
            self.assertEqual(audio.effects["purchase"].get_num_channels(), 0)
            audio.update("paused")
            pygame.mixer.music.stop()
            audio.update("paused")
            self.assertTrue(pygame.mixer.music.get_busy())
            self.assertEqual(pygame.mixer.music.get_volume(), 0)
            self.assertEqual(audio.forest.get_volume(), 0)
            self.assertTrue(all(sound.get_volume() == 0 for sound in audio.effects.values()))
            audio.set_volumes(preferences)
            self.assertEqual(audio.effects["tip"].get_num_channels(), 0)
            self.assertEqual(audio.effects["purchase"].get_num_channels(), 0)
            audio.play_effect("purchase")
            self.assertGreater(audio.effects["purchase"].get_num_channels(), 0)
            self.assertAlmostEqual(pygame.mixer.music.get_volume(), .44, delta=.01)
            self.assertAlmostEqual(audio.forest.get_volume(), .14, delta=.01)
            self.assertAlmostEqual(audio.effects["tip"].get_volume(), .56, delta=.01)

    def test_preference_write_failure_is_reported_to_caller(self):
        with patch("game.preferences.write_json", side_effect=PermissionError), self.assertLogs(
            "game.preferences", level="WARNING"
        ):
            self.assertFalse(save_preferences(Path("preferences.json"), Preferences()))

    def test_zero_volume_stops_and_suppresses_effects(self):
        defaults = Preferences()
        with patch.dict("os.environ", {"SDL_AUDIODRIVER": "dummy"}):
            self.addCleanup(pygame.mixer.quit)
            audio = CafeAudio(defaults)
            sound = audio.effects["purchase"]
            for field in ("master_volume", "effects_volume"):
                with self.subTest(field=field):
                    audio.play_effect("purchase")
                    self.assertGreater(sound.get_num_channels(), 0)
                    audio.set_volumes(replace(defaults, **{field: 0}))
                    self.assertEqual(sound.get_num_channels(), 0)
                    audio.play_effect("purchase")
                    audio.set_volumes(defaults)
                    self.assertEqual(sound.get_num_channels(), 0)

    def test_playlist_skips_failed_track_for_the_session(self):
        with patch.dict("os.environ", {"SDL_AUDIODRIVER": "dummy"}):
            self.addCleanup(pygame.mixer.quit)
            audio = CafeAudio(Preferences())
            load = pygame.mixer.music.load

            def load_track(path):
                if path.endswith("maple-morning.ogg"):
                    raise FileNotFoundError(path)
                load(path)

            with patch.object(pygame.mixer.music, "load", side_effect=load_track) as loader:
                with self.assertLogs("game.audio", level="WARNING") as logs:
                    for _ in range(3):
                        pygame.mixer.music.stop()
                        audio.update("title")
                        self.assertTrue(pygame.mixer.music.get_busy())
                self.assertEqual(len(logs.output), 1)
                self.assertEqual(loader.call_count, 4)
