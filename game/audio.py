"""Music, ambience, and short effects for the café."""

import logging

import pygame

from .config import ASSET_ROOT


AUDIO_DIR = ASSET_ROOT / "audio"
PLAYLIST = ("music/maple-morning.ogg", "music/lantern-evening.ogg")


def load_sound(name):
    path = AUDIO_DIR / f"{name}.ogg"
    try:
        return pygame.mixer.Sound(path)
    except (OSError, pygame.error):
        logging.getLogger(__name__).warning("Could not load café sound %s", path, exc_info=True)
        return None


class CafeAudio:
    def __init__(self, preferences):
        self.available = False
        self.music_available = False
        self.forest = None
        self.effects = {}
        self.track_index = -1
        self.failed_tracks = set()
        self.scene = "title"
        self.ambience_ducked = False
        try:
            pygame.mixer.init()
            pygame.mixer.set_reserved(1)
            self.ambience = pygame.mixer.Channel(0)
        except (OSError, pygame.error):
            logging.getLogger(__name__).info("Café audio is unavailable", exc_info=True)
            return
        self.forest = load_sound("ambience/forest")
        for name in ("menu", "purchase", "tip"):
            sound = load_sound(f"effects/{name}")
            if sound is not None:
                self.effects[name] = sound
        self.available = True
        self.music_available = True
        self.set_volumes(preferences)

    def set_volumes(self, preferences):
        if not self.available:
            return
        master = 0.0 if preferences.mute_all_sound else preferences.master_volume / 100
        self.music_volume = master * preferences.music_volume / 100
        pygame.mixer.music.set_volume(self.music_volume)
        self.ambience_volume = master * preferences.ambience_volume / 100
        self.update_ambience_gain()
        for sound in self.effects.values():
            sound.set_volume(master * preferences.effects_volume / 100)
            if sound.get_volume() == 0:
                sound.stop()

    def update_ambience_gain(self):
        if self.forest is not None:
            gain = 0.35 if self.ambience_ducked else 1.0
            # SDL_mixer owns channel volume during fades. Keep player gain on the sound.
            self.forest.set_volume(self.ambience_volume * gain)

    def play_effect(self, name):
        sound = self.effects.get(name)
        if self.available and sound is not None and sound.get_volume() > 0:
            sound.play()

    def update(self, scene):
        if not self.available:
            return
        if self.music_available and not pygame.mixer.music.get_busy():
            self.advance_music()
        if scene == self.scene:
            return
        previous, self.scene = self.scene, scene
        if self.forest is None:
            return
        if scene == "title":
            self.ambience.fadeout(350)
            return
        self.ambience_ducked = scene == "paused"
        self.update_ambience_gain()
        if previous == "title":
            self.ambience.play(self.forest, loops=-1, fade_ms=250)

    def advance_music(self):
        for _ in PLAYLIST:
            self.track_index = (self.track_index + 1) % len(PLAYLIST)
            if self.track_index in self.failed_tracks:
                continue
            try:
                pygame.mixer.music.load(str(AUDIO_DIR / PLAYLIST[self.track_index]))
                pygame.mixer.music.set_volume(self.music_volume)
                pygame.mixer.music.play()
            except (OSError, pygame.error):
                self.failed_tracks.add(self.track_index)
                logging.getLogger(__name__).warning("Could not play café music", exc_info=True)
            else:
                return
        self.music_available = False
