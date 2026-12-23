from contextlib import ExitStack
from dataclasses import dataclass, replace
import logging
from math import ceil

import pygame
from pygame._sdl2 import Window
from pygame._sdl2.video import messagebox

from .audio import CafeAudio
from .artwork import ArtworkError
from .config import ASSET_ROOT, load_settings, load_theme
from .cursor import install_cursor
from .economy import CafeEconomy
from .fonts import resolve_font
from .screens.game_screen import GameScreen, panel_geometry
from .screens.menu import Action, Menu, Screen
from .preferences import Preferences, load_preferences, preferences_path, save_preferences
from .progress import Progress, load_progress
from .session_lock import ProfileInUse, lock_profile
from .screens.settings_screen import Command, SettingsScreen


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
    if image.get_size() == (1, 1):
        frame = pygame.Surface(window_size)
        frame.fill(image.get_at((0, 0)))
        return frame
    crop = background_crop(image.get_rect(), window_size)
    return pygame.transform.smoothscale(image.subsurface(crop), window_size)


def load_background(path, bundled_name, fallback_color):
    bundled = ASSET_ROOT / "backgrounds" / bundled_name
    try:
        return pygame.image.load(str(path)).convert(), False
    except (OSError, pygame.error):
        logging.getLogger(__name__).warning("Could not load café background %s", path, exc_info=True)
    if path != bundled:
        try:
            return pygame.image.load(str(bundled)).convert(), True
        except (OSError, pygame.error):
            logging.getLogger(__name__).warning("Could not load bundled background %s", bundled, exc_info=True)
    fallback = pygame.Surface((1, 1))
    fallback.fill(fallback_color)
    return fallback, True


WINDOW_PRESETS = ((640, 360), (800, 450), (960, 540), (1280, 720), (1600, 900), (1920, 1080))


def fit_window_size(size, desktop):
    # Reserve room for window chrome and the taskbar when offering a preset.
    usable = (max(1, desktop[0] - 48), max(1, desktop[1] - 96))
    scale = min(1, usable[0] / size[0], usable[1] / size[1])
    return tuple(max(1, int(dimension * scale)) for dimension in size)


@dataclass(frozen=True)
class DisplayPreview:
    preferences: Preferences
    previous_size: tuple[int, int]
    deadline: int


class Application:
    def __init__(self, settings, theme, path, resize_hook):
        self.path = path
        self.resize_hook = resize_hook
        self.desktop = pygame.display.get_desktop_sizes()[0]
        default_size = fit_window_size(settings.size, self.desktop)
        self.defaults = Preferences(settings.fullscreen, default_size, settings.frame_rate)
        loaded = load_preferences(path, self.defaults)
        self.windowed_size = fit_window_size(loaded.window_size, self.desktop)
        self.preferences = replace(loaded, window_size=self.windowed_size)
        self.preview = None
        self.drawn_size = None
        self.settings_origin = Screen.TITLE
        self.paused_at = None
        self.pause_background = None
        self.pause_frame = None
        self.paused_duration = 0
        self.game_pointer = None
        self.window = None
        pygame.display.set_caption(settings.title)
        try:
            self.update_window_mode(self.windowed_size, self.preferences.fullscreen)
        except pygame.error:
            self.preferences = replace(self.preferences, fullscreen=False, window_size=default_size)
            self.windowed_size = default_size
            self.update_window_mode(default_size, False)
        install_cursor()
        font_path = resolve_font(theme.typography.font_file)
        font_fallback = theme.typography.font_file is not None and font_path is None
        if font_fallback:
            theme = replace(theme, typography=replace(theme.typography, font_file=None))
        image, menu_fallback = load_background(settings.background, "interface-background.png", theme.palette.panel)
        self.menu = Menu(settings.title, image, fit_background, theme)
        game_background = image
        game_fallback = False
        if settings.game_background is not None:
            game_background, game_fallback = load_background(
                settings.game_background, "game-background.png", "#561c29",
            )
        if menu_fallback or game_fallback:
            self.menu.notice = "A background could not load. Using a fallback."
        elif font_fallback:
            self.menu.notice = "The custom font could not load. Using the default font."
        self.game_screen = GameScreen(game_background, image, fit_background, settings.title, theme)
        self.progress_path = path.with_name("cafe-save.json")
        self.progress = None
        self.save_exists = False
        self.save_failed = False
        self.quit_save_failed = False
        try:
            self.progress = load_progress(self.progress_path)
        except (OSError, ValueError):
            self.save_exists = True
            self.menu.notice = "Could not load your café save."
        else:
            self.save_exists = self.progress is not None
            self.menu.has_progress = self.save_exists
        self.menu.use_preferences(self.preferences)
        sizes = {value for value in WINDOW_PRESETS if fit_window_size(value, self.desktop) == value}
        sizes.update((self.windowed_size, default_size))
        self.settings = SettingsScreen(theme, self.defaults, tuple(sorted(sizes)))
        self.audio = CafeAudio(self.preferences)
        self.settings.audio_available = self.audio.available
        self.settings.music_available = self.audio.music_available
        self.settings.ambience_available = self.audio.forest is not None
        self.settings.effects_available = bool(self.audio.effects)
        self.settings.effects_partial = 0 < len(self.audio.effects) < 3
        self.attach_resize_hook(self.preferences.fullscreen)

    def attach_resize_hook(self, fullscreen):
        if not fullscreen and pygame.display.get_driver() == "windows":
            from .platform.windows_resize import repaint_during_resize

            hwnd = pygame.display.get_wm_info()["window"]
            self.resize_hook.enter_context(repaint_during_resize(hwnd, self.draw_frame))

    def set_display(self, size, fullscreen):
        self.resize_hook.close()
        self.update_window_mode(size, fullscreen)
        self.attach_resize_hook(fullscreen)

    def update_window_mode(self, size, fullscreen):
        if self.window is None:
            # Prepare the display without exposing an empty window during asset loading.
            initial_size = self.desktop if fullscreen else size
            pygame.display.set_mode(initial_size, pygame.RESIZABLE | pygame.HIDDEN)
            # Pygame 2.6.1's SDL event handling borrows this Python reference.
            self.window = Window.from_display_module()
        if fullscreen:
            if not pygame.display.is_fullscreen():
                self.window.set_fullscreen(desktop=True)
            return
        if pygame.display.is_fullscreen():
            self.window.set_windowed()
        if self.window.size != size:
            self.window.size = size

    def commit(self, preferences):
        if preferences.ui_scale != self.preferences.ui_scale:
            self.drawn_size = None
        self.preferences = preferences
        self.menu.use_preferences(preferences)
        self.audio.set_volumes(preferences)
        self.settings.preferences_saved = save_preferences(self.path, preferences)

    def restore_display(self, previous_size, notice):
        desktop = pygame.display.get_desktop_sizes()[0]
        if any(value > limit for value, limit in zip(previous_size, desktop)):
            previous_size = fit_window_size(previous_size, desktop)
        try:
            self.set_display(previous_size, self.preferences.fullscreen)
        except pygame.error:
            safe_size = fit_window_size(self.defaults.window_size, desktop)
            self.set_display(safe_size, False)
            self.preferences = replace(self.preferences, fullscreen=False, window_size=safe_size)
            self.menu.use_preferences(self.preferences)
            self.windowed_size = safe_size
            self.settings.notice = "The previous mode is unavailable. Using Windowed mode."
        else:
            self.windowed_size = previous_size
            self.settings.notice = notice

    def apply(self, updated, now, reset=False):
        current = self.preferences
        mode_changed = updated.fullscreen != current.fullscreen
        size_changed = updated.window_size != current.window_size
        if not mode_changed and (updated.fullscreen or not (size_changed or reset)):
            if updated.fullscreen and (size_changed or reset):
                self.windowed_size = updated.window_size
            if updated != current or not self.settings.preferences_saved:
                self.commit(updated)
            return

        previous = self.windowed_size if current.fullscreen else pygame.display.get_surface().get_size()
        target = updated.window_size if size_changed or reset else previous
        try:
            self.set_display(target, updated.fullscreen)
        except pygame.error:
            self.restore_display(previous, "That display mode could not be applied.")
            return
        self.windowed_size = target
        self.drawn_size = None
        if mode_changed:
            self.preview = DisplayPreview(updated, previous, now + 10_000)
            self.settings.open_dialog()
        else:
            self.commit(updated)

    def resolve_preview(self, keep):
        preview, self.preview = self.preview, None
        self.drawn_size = None
        if keep:
            self.commit(preview.preferences)
        else:
            self.restore_display(preview.previous_size, "Previous display settings restored.")

    def tick_preview(self, now):
        if self.preview is not None and now >= self.preview.deadline:
            self.resolve_preview(keep=False)
            return True
        return False

    def show_screen(self, screen):
        self.menu.show(screen)
        self.drawn_size = None
        self.pause_background = None
        self.pause_frame = None

    def draw_frame(self, size):
        frame = self.render_frame(size)
        self.drawn_size = size
        return frame

    def render_frame(self, size):
        if self.menu.screen is Screen.GAME:
            frame = self.game_screen.draw(
                size, self.preferences.text_scale, self.game_pointer, self.preferences.high_contrast,
            )
            self.draw_pause_button(frame)
            if self.save_failed:
                frame = frame.copy()
                notice = ("Save failed. Closing again retries the save, then exits." if self.quit_save_failed
                          else "Could not save progress. Retrying during play.")
                self.menu.draw_scaled_text(
                    frame, notice,
                    self.menu.button_font, "#fff5e9", (size[0] // 2, max(1, size[1] // 20)),
                    size[0] * 0.9, 0.8,
                )
            return frame
        if self.menu.screen is Screen.PAUSED:
            area, _ = self.menu.layout(size, self.preferences.fullscreen)
            if self.pause_frame is None or self.pause_frame.get_size() != size:
                self.pause_frame = self.game_screen.draw(size, self.preferences.text_scale).copy()
                shade = pygame.Surface(size)
                shade.set_alpha(145)
                self.pause_frame.blit(shade, (0, 0))
                self.pause_background = self.pause_frame.subsurface(area).copy()
            else:
                self.pause_frame.blit(self.pause_background, area.topleft)
            return self.menu.draw(size, self.preferences.fullscreen, self.pause_frame)
        if self.menu.screen is not Screen.SETTINGS:
            return self.menu.draw(size, self.preferences.fullscreen)
        frame = self.menu.background_frame(size)
        seconds = None
        preferences = self.preferences
        if self.preview is not None:
            seconds = max(0, ceil((self.preview.deadline - pygame.time.get_ticks()) / 1000))
            preferences = self.preview.preferences
        self.settings.draw(frame, preferences, seconds)
        return frame

    def pause_button_rect(self, size):
        panel, scale = panel_geometry(size)
        scale *= self.preferences.ui_scale / 100
        gap = max(1, round(10 * scale))
        height = min(max(1, panel.top - 2 * gap), max(1, round(38 * scale)))
        width = min(panel.width, max(1, round(96 * scale)))
        button = pygame.Rect(0, 0, width, height)
        button.bottomright = (panel.right, max(height, panel.top - gap))
        return button

    def draw_pause_button(self, frame):
        button = self.pause_button_rect(frame.get_size())
        if not button.width:
            return
        palette = self.menu.theme.palette
        radius = max(1, button.height // 4)
        hovered = button.collidepoint(pygame.mouse.get_pos())
        fill = palette.primary_button if hovered else palette.panel
        text = palette.primary_text if hovered else palette.heading_text
        border = self.menu.theme.strong_focus if hovered and self.preferences.high_contrast else palette.panel_border
        pygame.draw.rect(frame, fill, button, border_radius=radius)
        pygame.draw.rect(frame, border, button, width=max(1, button.height // 18), border_radius=radius)
        self.menu.draw_scaled_text(
            frame, "Pause", self.menu.button_font, text, button.center, button.width * 0.8,
            button.height / 42,
        )

    def game_time(self, now):
        return (now if self.paused_at is None else self.paused_at) - self.paused_duration

    def pause_game(self, now):
        # The cached gameplay frame includes the Pause button.
        self.game_screen.frame_key = None
        self.paused_at = now
        game_now = self.game_time(now)
        sale_due = game_now >= self.game_screen.economy.next_sale
        self.game_screen.advance(game_now)
        if sale_due:
            self.save_progress(game_now)
        self.show_screen(Screen.PAUSED)

    def resume_game(self, now):
        self.paused_duration += now - self.paused_at
        self.paused_at = None
        if self.save_failed:
            self.menu.notice = "Could not save progress. Retrying during play."
        self.quit_save_failed = False
        self.game_pointer = pygame.mouse.get_pos()
        self.show_screen(Screen.GAME)

    def enter_game(self, now, economy):
        self.paused_at = None
        self.paused_duration = 0
        self.game_pointer = pygame.mouse.get_pos()
        self.game_screen.start(now, economy)
        self.show_screen(Screen.GAME)

    def open_settings(self):
        self.settings_origin = self.menu.screen
        self.settings.open()
        self.show_screen(Screen.SETTINGS)

    def save_progress(self, now, economy=None):
        economy = self.game_screen.economy if economy is None else economy
        progress = Progress.capture(economy, now)
        try:
            progress.save(self.progress_path)
        except OSError:
            logging.getLogger(__name__).warning("Could not save café progress", exc_info=True)
            self.save_failed = True
            self.menu.notice = "Could not save café progress."
            return False
        self.progress = progress
        self.save_exists = True
        self.save_failed = False
        self.quit_save_failed = False
        self.menu.has_progress = True
        self.menu.notice = ""
        return True

    def new_game(self, now):
        economy = CafeEconomy(now)
        if self.save_progress(now, economy):
            self.enter_game(now, economy)
        else:
            self.show_screen(Screen.TITLE)

    def handle(self, event, size, now):
        if event.type == pygame.QUIT:
            if self.menu.screen is Screen.GAME or self.paused_at is not None:
                if self.quit_save_failed and self.drawn_size is None:
                    return True
                game_now = self.game_time(now)
                self.game_screen.economy.advance(game_now)
                if not self.save_progress(game_now):
                    if self.quit_save_failed:
                        return False
                    self.quit_save_failed = True
                    self.drawn_size = None
                    if self.paused_at is not None:
                        if self.preview is not None:
                            self.resolve_preview(keep=False)
                        self.show_screen(Screen.PAUSED)
                        self.menu.notice = "Save failed. Closing again retries the save, then exits."
                    return True
            return False
        if event.type in (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN, pygame.MOUSEWHEEL):
            if self.drawn_size != size:
                return True
        elif event.type == pygame.KEYDOWN and self.drawn_size is None:
            return True
        if self.menu.screen is Screen.GAME:
            if event.type in (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN):
                self.game_pointer = event.pos
            elif event.type in (pygame.WINDOWLEAVE, pygame.WINDOWFOCUSLOST):
                self.game_pointer = None
            if event.type == pygame.KEYDOWN and self.preferences.bindings.matches("back", event.key):
                self.audio.play_effect("menu")
                self.pause_game(now)
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if self.pause_button_rect(size).collidepoint(event.pos):
                    self.audio.play_effect("menu")
                    self.pause_game(now)
                    return True
                now = self.game_time(now)
                economy = self.game_screen.economy
                sale_due = now >= economy.next_sale
                effect = self.game_screen.click(event.pos, size, self.preferences.text_scale, now)
                if effect:
                    self.audio.play_effect(effect)
                if effect or (sale_due and now < economy.next_sale):
                    self.save_progress(now)
            return True
        if self.menu.screen is Screen.SETTINGS:
            preferences = self.preview.preferences if self.preview else self.preferences
            had_binding_prompt = self.settings.capture is not None
            command = self.settings.handle(event, size, preferences, self.preview is not None)
            if had_binding_prompt and self.settings.capture is None:
                self.drawn_size = None
            if command is Command.BACK:
                self.show_screen(self.settings_origin)
            elif command in (Command.KEEP, Command.REVERT):
                self.resolve_preview(keep=command is Command.KEEP)
            elif command is Command.RESET_DISPLAY:
                self.apply(self.settings.reset(self.preferences), now, reset=True)
            elif isinstance(command, Preferences):
                self.apply(command, now)
            if command is not None:
                self.audio.play_effect("menu")
            return True

        action = self.menu.handle(event, size, self.preferences.fullscreen)
        if action is not None:
            self.audio.play_effect("menu")
        if action is Action.START:
            if self.save_exists:
                self.show_screen(Screen.CONFIRM_NEW_GAME)
            else:
                self.new_game(now)
        elif action is Action.REPLACE_SAVE:
            self.new_game(now)
        elif action is Action.CONTINUE and self.progress is not None:
            self.enter_game(now, self.progress.resume(now))
        elif action is Action.RESUME or (action is Action.BACK and self.menu.screen is Screen.PAUSED):
            self.resume_game(now)
        elif action is Action.SAVE_AND_TITLE:
            if self.save_progress(self.game_time(now)):
                self.paused_at = None
                self.show_screen(Screen.TITLE)
            else:
                self.menu.notice = "Could not save. Select Save & Main Menu to retry."
        elif action is Action.SETTINGS:
            self.open_settings()
        elif action is Action.BACK:
            self.show_screen(Screen.TITLE)
        return action is not Action.QUIT

    def run(self):
        clock = pygame.time.Clock()
        screen = pygame.display.get_surface()
        frame = self.draw_frame(screen.get_size())
        screen.blit(frame, (0, 0))
        pygame.display.flip()
        self.window.show()
        # Showing a fullscreen window can recreate its display surface.
        screen = pygame.display.get_surface()
        if screen.get_size() != frame.get_size():
            frame = self.draw_frame(screen.get_size())
        screen.blit(frame, (0, 0))
        pygame.display.flip()
        redraw = False
        last_seconds = None
        while True:
            now = pygame.time.get_ticks()
            events = pygame.event.get()
            timed_out = self.tick_preview(now)
            redraw = timed_out or redraw
            for event in events:
                if timed_out and event.type != pygame.QUIT:
                    continue
                if not self.handle(event, pygame.display.get_surface().get_size(), now):
                    return
            screen = pygame.display.get_surface()
            audio_scene = ("game" if self.menu.screen is Screen.GAME
                           else "paused" if self.paused_at is not None else "title")
            self.audio.update(audio_scene)
            if self.settings.music_available != self.audio.music_available:
                self.settings.music_available = self.audio.music_available
                redraw = True
            seconds = None if not self.preview else ceil((self.preview.deadline - now) / 1000)
            animating = False
            if self.menu.screen is Screen.GAME:
                game_now = self.game_time(now)
                sale_due = game_now >= self.game_screen.economy.next_sale
                animating = self.game_screen.advance(game_now)
                if sale_due:
                    self.save_progress(game_now)
            if all(screen.get_size()) and (redraw or events or animating or seconds != last_seconds):
                screen.blit(self.draw_frame(screen.get_size()), (0, 0))
                pygame.display.flip()
                redraw = False
                last_seconds = seconds
            clock.tick(self.preferences.frame_rate)


def main():
    try:
        settings = load_settings()
    except (OSError, ValueError, KeyError, TypeError) as error:
        show_launch_error("Lantern Leaf Café", f"Could not read settings.toml.\n{error}")
        return
    try:
        theme = load_theme()
    except (OSError, ValueError, KeyError, TypeError) as error:
        show_launch_error(settings.title, f"Could not read theme.toml.\n{error}")
        return
    path = preferences_path(settings.game_id)
    with ExitStack() as stack:
        try:
            stack.enter_context(lock_profile(path))
        except ProfileInUse:
            show_launch_error(settings.title, "The café is already open. Close the other window before starting again.")
            return
        except OSError as error:
            show_launch_error(settings.title, f"Could not lock your café profile.\n{error}")
            return
        stack.callback(pygame.quit)
        pygame.display.init()
        pygame.font.init()
        with ExitStack() as resize_hook:
            try:
                application = Application(settings, theme, path, resize_hook)
            except ArtworkError as error:
                show_launch_error(settings.title, f"{error}\nRestore the game files and try again.")
                return
            application.run()


def show_launch_error(title, message):
    try:
        messagebox(title, message, warn=True, buttons=("OK",), return_button=0, escape_button=0)
    except pygame.error:
        logging.getLogger(__name__).warning("%s: %s", title, message)
