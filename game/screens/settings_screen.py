"""Settings presentation and input. The application applies and saves changes."""

from dataclasses import dataclass, replace
from enum import Enum, auto

import pygame

from ..controls import MENU_ACTIONS, assignable, key_label
from .menu import fit_ui_scale
from ..preferences import AUDIO_FIELDS, FRAME_RATES, SCALES, VOLUMES


CATEGORIES = ("Display", "Audio", "Accessibility", "Controls")
RETURN_BUTTON = "return_to_previous"


class Command(Enum):
    BACK = auto()
    KEEP = auto()
    REVERT = auto()
    RESET_DISPLAY = auto()


@dataclass(frozen=True)
class Option:
    name: str
    label: str
    values: tuple = ()
    enabled: bool = True


class SettingsScreen:
    def __init__(self, theme, defaults, sizes):
        self.theme = theme
        self.defaults = defaults
        self.sizes = sizes
        self.audio_available = True
        self.music_available = True
        self.ambience_available = True
        self.effects_available = True
        self.effects_partial = False
        self.preferences_saved = True
        self.open()
        path = theme.typography.font_file
        self.font_path = str(path) if path else None
        self.fonts = {}

    def open(self):
        self.category = "Display"
        self.focus = "fullscreen"
        self.pointer_position = None
        self.keyboard_focus = True
        self.slot = 0
        self.control_offset = 0
        self.capture = None
        self.conflict = None
        self.binding_prompt_drawn = False
        self.notice = ""
        self.open_dialog()

    def open_dialog(self):
        self.dialog_focus = 0

    def options(self, preferences):
        if self.category == "Display":
            return [
                Option("fullscreen", "Window Mode", (False, True)),
                Option("window_size", "Window Size", self.sizes, not preferences.fullscreen),
                Option("frame_rate", "Frame Rate Limit", FRAME_RATES),
            ]
        if self.category == "Accessibility":
            return [
                Option("ui_scale", "UI Scale", SCALES),
                Option("text_scale", "Text Size", SCALES),
                Option("high_contrast", "High-Contrast Focus", (False, True)),
            ]
        if self.category == "Audio":
            channels = (self.music_available, self.ambience_available, self.effects_available)
            enabled = (any(channels), *channels)
            return [Option("mute_all_sound", "Game Sound", (False, True))] + [
                Option(name, label, VOLUMES, self.audio_available and available)
                for name, label, available in zip(AUDIO_FIELDS, ("Master", "Music", "Ambience", "Sound Effects"), enabled)
            ]
        if self.category == "Controls":
            return [Option(name, action.label) for name, action in MENU_ACTIONS.items()]
        return []

    def geometry(self, size, preferences):
        narrow = size[0] < size[1] * 1.23
        width, height = (640, 720) if narrow else (1032, 606)
        available = min(size[0] / (width + 24), size[1] / (height + 24))
        scale = fit_ui_scale(available, 1.15, preferences.ui_scale)
        target = pygame.Rect(0, 0, max(1, round(width * scale)), max(1, round(height * scale)))
        target.center = (size[0] // 2, size[1] // 2)
        tabs = {}
        for index, name in enumerate(CATEGORIES):
            if narrow:
                tabs[name] = pygame.Rect(26 + index * 148, 94, 140, 52)
            else:
                tabs[name] = pygame.Rect(35, 126 + index * 61, 196, 49)
        left, top = (26, 210) if narrow else (288, 178)
        content = pygame.Rect(left, top, width - left - 38, height - top - 112)
        row_step, row_height = (48, 42) if self.category == "Controls" else (69, 57)
        if self.category == "Audio":
            row_step, row_height = 58, 49
        options = self.options(preferences)
        if self.category == "Controls":
            count = self.visible_controls(height, top)
            options = options[self.control_offset:self.control_offset + count]
        rows = {
            option.name: pygame.Rect(content.x, content.y + index * row_step, content.width, row_height)
            for index, option in enumerate(options)
        }
        footer = {
            "reset": pygame.Rect(35, height - 79, 285, 48),
            RETURN_BUTTON: pygame.Rect(width - 193, height - 79, 155, 48),
        }
        return target, (width, height), tabs, content, rows, footer

    @staticmethod
    def choice_rect(row):
        width = min(251, int(row.width * 0.45))
        return pygame.Rect(row.right - width - 14, row.y + 8, width, row.height - 16)

    @staticmethod
    def binding_rects(row):
        width = min(154, int(row.width * 0.24))
        right = pygame.Rect(row.right - width - 14, row.y + 4, width, row.height - 8)
        return right.move(-width - 10, 0), right

    @staticmethod
    def visible_controls(height, top):
        return max(1, (height - top - 130) // 48)

    @staticmethod
    def value_label(option, preferences):
        value = getattr(preferences, option.name)
        if option.name == "fullscreen":
            return "Fullscreen" if value else "Windowed"
        if option.name == "window_size":
            return f"{value[0]} × {value[1]}"
        if option.name == "frame_rate":
            return f"{value} FPS"
        if option.name == "mute_all_sound":
            return "Off" if value else "On"
        if option.name == "high_contrast":
            return "On" if value else "Off"
        return f"{value}%"

    def select_category(self, name):
        self.category = name
        self.focus = name
        self.slot = 0
        self.control_offset = 0
        self.notice = ""

    def reset(self, preferences):
        fields = {
            "Display": ("fullscreen", "window_size", "frame_rate"),
            "Audio": ("mute_all_sound", *AUDIO_FIELDS),
            "Accessibility": ("ui_scale", "text_scale", "high_contrast"),
            "Controls": ("bindings",),
        }.get(self.category, ())
        return replace(preferences, **{field: getattr(self.defaults, field) for field in fields})

    def activate(self, name, preferences, direction=1):
        if name in CATEGORIES:
            self.select_category(name)
            return None
        if name == RETURN_BUTTON:
            return Command.BACK
        if name == "reset":
            if self.category == "Display":
                return Command.RESET_DISPLAY
            return self.reset(preferences)
        for option in self.options(preferences):
            if option.name == name and option.enabled:
                if name in MENU_ACTIONS:
                    self.capture = (name, self.slot)
                    self.binding_prompt_drawn = False
                    self.notice = ""
                    return None
                current = getattr(preferences, name)
                index = option.values.index(current) if current in option.values else -1
                index += direction
                if name in AUDIO_FIELDS:
                    index = max(0, min(index, len(option.values) - 1))
                return replace(preferences, **{name: option.values[index % len(option.values)]})
        return None

    @staticmethod
    def dialog_buttons(size):
        center = size[0] // 2
        y = size[1] // 2 + 28
        return (pygame.Rect(center - 217, y, 206, 49), pygame.Rect(center + 11, y, 206, 49))

    def dialog_input(self, event, point, size, bindings):
        if event.type == pygame.KEYDOWN:
            key = event.key
            if key == pygame.K_TAB or bindings.matches("left", key) or bindings.matches("right", key):
                self.dialog_focus = 1 - self.dialog_focus
            elif bindings.matches("confirm", key):
                return (Command.KEEP, Command.REVERT)[self.dialog_focus]
            elif bindings.matches("back", key):
                return Command.REVERT
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for rect, result in zip(self.dialog_buttons(size), (Command.KEEP, Command.REVERT)):
                if rect.collidepoint(point):
                    return result
        return None

    def clear_capture(self, preferences):
        slot = self.capture
        if preferences.bindings.key(slot) is None or not preferences.bindings.can_clear(slot):
            self.notice = "This action needs a key. Choose a replacement or cancel."
            return None
        self.capture = None
        self.notice = ""
        return replace(preferences, bindings=preferences.bindings.set_key(slot, None))

    def handle_binding_dialog(self, event, point, size, preferences):
        if not self.binding_prompt_drawn:
            return None
        bindings = preferences.bindings
        if self.conflict:
            decision = self.dialog_input(event, point, size, bindings)
            if decision is None:
                return None
            owner, key, previous = self.conflict
            slot, self.capture, self.conflict = self.capture, None, None
            self.notice = ""
            if decision is Command.KEEP:
                return replace(preferences, bindings=bindings.set_key(owner, previous).set_key(slot, key))
            return None

        clear, cancel = self.dialog_buttons(size)
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if cancel.collidepoint(point):
                self.capture = None
                self.notice = ""
            elif (clear.collidepoint(point) and bindings.key(self.capture) is not None
                  and bindings.can_clear(self.capture)):
                return self.clear_capture(preferences)
            return None
        if event.type != pygame.KEYDOWN:
            return None
        key = event.key
        if key == pygame.K_ESCAPE:
            self.capture = None
            self.notice = ""
            return None
        if key in (pygame.K_DELETE, pygame.K_BACKSPACE):
            return self.clear_capture(preferences)
        if not assignable(key):
            self.notice = "That key is reserved. Press another key."
            return None
        slot = self.capture
        owner = bindings.owner(key)
        if owner and owner != slot:
            previous = bindings.key(slot)
            if not assignable(previous):
                if not bindings.can_clear(owner):
                    self.notice = "That action needs its key. Choose a different key."
                    return None
                previous = None
            self.conflict = (owner, key, previous)
            self.binding_prompt_drawn = False
            self.open_dialog()
            return None
        self.capture = None
        self.notice = ""
        return replace(preferences, bindings=bindings.set_key(slot, key))

    @staticmethod
    def logical_point(position, target, size):
        return ((position[0] - target.x) * size[0] / target.width,
                (position[1] - target.y) * size[1] / target.height)

    def handle(self, event, size, preferences, preview=False):
        if event.type in (pygame.WINDOWLEAVE, pygame.WINDOWFOCUSLOST):
            self.pointer_position = None
            return None
        if event.type == pygame.MOUSEMOTION:
            self.pointer_position = event.pos
            return None
        if event.type == pygame.KEYDOWN:
            self.keyboard_focus = True
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self.pointer_position = event.pos
            self.keyboard_focus = False

        target, logical_size, tabs, content, rows, footer = self.geometry(size, preferences)
        point = self.logical_point(event.pos, target, logical_size) if hasattr(event, "pos") else (-1, -1)
        if preview:
            return self.dialog_input(event, point, logical_size, preferences.bindings)
        if self.capture:
            return self.handle_binding_dialog(event, point, logical_size, preferences)
        if event.type == pygame.MOUSEWHEEL and self.category == "Controls":
            count = self.visible_controls(logical_size[1], content.top)
            maximum = max(0, len(MENU_ACTIONS) - count)
            self.control_offset = max(0, min(maximum, self.control_offset - event.y))
            names = list(MENU_ACTIONS)
            if self.focus in MENU_ACTIONS and self.focus not in names[self.control_offset:self.control_offset + count]:
                self.focus = names[self.control_offset]
            return None

        options = [option.name for option in self.options(preferences) if option.enabled]
        controls = options + ["reset", RETURN_BUTTON]
        if event.type == pygame.KEYDOWN:
            key = event.key
            bindings = preferences.bindings
            up = bindings.matches("up", key)
            down = bindings.matches("down", key)
            left = bindings.matches("left", key)
            right = bindings.matches("right", key)
            if bindings.matches("back", key):
                return Command.BACK
            if key == pygame.K_TAB:
                targets = [(name, slot) for name in (*CATEGORIES, *controls)
                           for slot in range(2 if self.category == "Controls" and name in MENU_ACTIONS else 1)]
                direction = -1 if getattr(event, "mod", 0) & pygame.KMOD_SHIFT else 1
                current = (self.focus, self.slot if self.focus in MENU_ACTIONS else 0)
                index = targets.index(current) if current in targets else -1
                self.focus, self.slot = targets[(index + direction) % len(targets)]
            elif self.focus in CATEGORIES and (up or down or left or right):
                direction = -1 if up or left else 1
                self.select_category(CATEGORIES[(CATEGORIES.index(self.focus) + direction) % len(CATEGORIES)])
            elif up or down:
                index = controls.index(self.focus) if self.focus in controls else -1
                self.focus = controls[(index + (1 if down else -1)) % len(controls)]
            elif bindings.matches("confirm", key):
                if self.focus in CATEGORIES:
                    self.select_category(self.focus)
                    self.focus = next(
                        (option.name for option in self.options(preferences) if option.enabled), RETURN_BUTTON
                    )
                else:
                    return self.activate(self.focus, preferences)
            elif (left or right) and self.focus in options:
                if self.category == "Controls":
                    self.slot = int(right)
                else:
                    return self.activate(self.focus, preferences, -1 if left else 1)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for name, rect in (tabs | rows | footer).items():
                if not rect.collidepoint(point) or name not in (*CATEGORIES, *controls):
                    continue
                self.focus = name
                if self.category == "Controls" and name in rows:
                    for index, binding in enumerate(self.binding_rects(rect)):
                        if binding.collidepoint(point):
                            self.slot = index
                            return self.activate(name, preferences)
                    break
                if name not in rows or self.choice_rect(rect).collidepoint(point):
                    direction = -1 if name in rows and point[0] < self.choice_rect(rect).centerx else 1
                    return self.activate(name, preferences, direction)
                break
        if self.category == "Controls" and self.focus in MENU_ACTIONS and self.focus not in rows:
            count = self.visible_controls(logical_size[1], content.top)
            index = list(MENU_ACTIONS).index(self.focus)
            self.control_offset = index if index < self.control_offset else index - count + 1
        return None

    def draw(self, frame, preferences, seconds=None):
        theme = self.theme
        colors = theme.palette
        focus = theme.strong_focus if preferences.high_contrast else colors.focus_border
        target, size, tabs, content, rows, footer = self.geometry(frame.get_size(), preferences)
        pointer = (self.logical_point(self.pointer_position, target, size)
                   if self.pointer_position is not None else (-1, -1))
        panel = pygame.Surface(size, pygame.SRCALPHA)
        panel.fill(colors.panel)

        def text(label, size, point, color=colors.heading_text, anchor="topleft", max_width=None):
            font_size = max(1, round(size * preferences.text_scale / 100))
            if font_size not in self.fonts:
                self.fonts[font_size] = pygame.font.Font(self.font_path, font_size)
            label = self.fonts[font_size].render(label, True, color)
            if max_width and label.get_width() > max_width:
                height = max(1, round(label.get_height() * max_width / label.get_width()))
                label = pygame.transform.smoothscale(label, (max_width, height))
            panel.blit(label, label.get_rect(**{anchor: point}))

        def box(rect, color, outline=None):
            pygame.draw.rect(panel, color, rect, border_radius=theme.layout.button_radius)
            if outline:
                pygame.draw.rect(panel, outline, rect, width=3 if preferences.high_contrast else 2,
                                 border_radius=theme.layout.button_radius)

        text("Settings", theme.typography.heading_size, (35, 28), max_width=size[0] - 70)
        pygame.draw.line(panel, colors.panel_border, (35, 92), (size[0] - 38, 92), 2)
        for name, rect in tabs.items():
            active = name == self.category
            hovered = rect.collidepoint(pointer)
            focused = self.keyboard_focus and name == self.focus
            fill = theme.settings_selected if active else theme.settings_hover if hovered else colors.panel
            outline = None
            if focused:
                outline = theme.strong_focus if preferences.high_contrast else colors.heading_text
            box(rect, fill, outline)
            if active:
                accent = pygame.Rect(rect.left + 9, rect.centery - 12, 4, 24)
                pygame.draw.rect(panel, theme.settings_active_accent, accent, border_radius=2)
            text(name, theme.typography.button_size, rect.center, anchor="center", max_width=rect.width - 30)
        if size[0] > 640:
            pygame.draw.line(panel, colors.panel_border, (258, 120), (258, size[1] - 112), 2)
        heading = "Menu Navigation" if self.category == "Controls" else self.category
        text(heading, 38, (content.x, content.y - 49), max_width=content.width)
        if self.category == "Controls":
            first_row = next(iter(rows.values()))
            for rect, label in zip(self.binding_rects(first_row), ("Primary", "Alternate")):
                text(label, 20, (rect.centerx, first_row.y - 13), anchor="center",
                     max_width=rect.width)
        for option in self.options(preferences):
            if option.name not in rows:
                continue
            row = rows[option.name]
            control = self.category == "Controls"
            targets = self.binding_rects(row) if control else (self.choice_rect(row),)
            box(row, theme.settings_row)
            text(option.label, theme.typography.button_size, (row.x + 16, row.centery), anchor="midleft",
                 max_width=targets[0].x - row.x - 29)
            if option.name == "mute_all_sound":
                selection = targets[0]
                focused = option.name == self.focus
                hovered = selection.collidepoint(pointer)
                box(selection, theme.settings_hover if hovered else colors.panel,
                    focus if focused else colors.button_border)
                track = pygame.Rect(0, 0, 48, 24)
                track.midright = (selection.right - 10, selection.centery)
                sound_on = not preferences.mute_all_sound
                pygame.draw.rect(panel, colors.primary_button if sound_on else theme.settings_row,
                                 track, border_radius=track.height // 2)
                pygame.draw.rect(panel, colors.heading_text, track, width=1, border_radius=track.height // 2)
                thumb_x = track.right - 12 if sound_on else track.left + 12
                pygame.draw.circle(panel, colors.heading_text, (thumb_x, track.centery), 8)
                text(self.value_label(option, preferences), 25,
                     ((selection.left + track.left) // 2, selection.centery),
                     anchor="center", max_width=track.left - selection.left - 12)
                continue
            for index, selection in enumerate(targets):
                label = key_label(preferences.bindings.key((option.name, index))) if control else (
                    self.value_label(option, preferences)
                )
                focused = option.name == self.focus and (not control or index == self.slot)
                if option.enabled:
                    hovered = selection.collidepoint(pointer)
                    box(selection, theme.settings_hover if hovered else colors.panel,
                        focus if focused else colors.button_border)
                arrows = option.values and option.enabled
                inset = 37 if arrows else 10
                text(label, 25, selection.center, anchor="center", max_width=selection.width - 2 * inset)
                if arrows:
                    text("‹", 32, (selection.left + 19, selection.centery), anchor="center")
                    text("›", 32, (selection.right - 19, selection.centery), anchor="center")

        notice = self.notice
        if self.category == "Audio" and not self.audio_available:
            notice = "Audio output is unavailable."
        elif self.category == "Audio":
            unavailable = [
                label for label, available in (
                    ("music", self.music_available), ("ambience", self.ambience_available),
                    ("sound effects", self.effects_available),
                ) if not available
            ]
            if self.effects_partial:
                unavailable.append("some sound effects")
            if unavailable:
                notice = "Unavailable audio: " + ", ".join(unavailable) + "."
        elif self.category == "Controls":
            notice = notice or "Enter and Esc always work · Tab moves between controls"
        elif self.category == "Display" and preferences.fullscreen:
            notice = notice or "Window size is available in Windowed mode."
        if notice:
            text(notice, 21, (content.x, size[1] - 134), max_width=content.width)
        if not self.preferences_saved:
            text("Settings could not be saved. Changes apply for this session.", 15,
                 (size[0] // 2, size[1] - 4), anchor="midbottom", max_width=size[0] - 76)

        pygame.draw.line(panel, colors.panel_border,
                         (35, size[1] - 105), (size[0] - 38, size[1] - 105), 2)
        for name, rect in footer.items():
            primary = name == RETURN_BUTTON
            outline = focus if self.focus == name or rect.collidepoint(pointer) else colors.button_border
            box(rect, colors.primary_button if primary else colors.button, outline)
            label = "Back" if primary else f"Restore {self.category} Defaults"
            text(label, 27, rect.center, colors.primary_text if primary else colors.button_text,
                 "center", rect.width - 20)
        if seconds is not None or self.capture:
            shade = pygame.Surface(size, pygame.SRCALPHA)
            shade.fill((20, 14, 25, 145))
            panel.blit(shade, (0, 0))
            card = pygame.Rect(0, 0, 480, 190)
            card.center = (size[0] // 2, size[1] // 2)
            box(card, colors.panel, colors.panel_border)
            if seconds is not None:
                heading, message = "Keep these display settings?", f"Reverting in {seconds} seconds"
                labels = ("Keep Changes", "Revert")
                focused = self.dialog_focus
            elif self.conflict:
                owner, key, previous = self.conflict
                heading = "This key is already assigned"
                message = f"{key_label(key)} controls {MENU_ACTIONS[owner[0]].label}."
                labels = ("Swap Keys" if previous is not None else "Move Key", "Cancel")
                focused = self.dialog_focus
            else:
                action, slot = self.capture
                heading = f"Press a key for {MENU_ACTIONS[action].label}"
                message = self.notice or ("Primary binding" if slot == 0 else "Alternate binding")
                can_clear = (preferences.bindings.key(self.capture) is not None
                             and preferences.bindings.can_clear(self.capture))
                labels = ("Clear Binding" if can_clear else "", "Cancel")
                focused = 1
            text(heading, 34, (card.centerx, card.y + 43), anchor="center", max_width=430)
            text(message, 24, (card.centerx, card.y + 83), anchor="center", max_width=430)
            for index, (rect, label) in enumerate(zip(self.dialog_buttons(size), labels)):
                if label:
                    box(rect, colors.primary_button if index == focused else colors.button,
                        focus if index == focused else colors.button_border)
                    text(label, 26, rect.center, anchor="center", max_width=rect.width - 16)
        pygame.draw.rect(panel, colors.panel_border, panel.get_rect(),
                         width=max(1, theme.layout.panel_border_width), border_radius=theme.layout.panel_radius)
        corners = pygame.Surface(size, pygame.SRCALPHA)
        pygame.draw.rect(corners, (255, 255, 255, 255), corners.get_rect(),
                         border_radius=theme.layout.panel_radius)
        panel.blit(corners, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        frame.blit(pygame.transform.smoothscale(panel, target.size), target)
        if seconds is None and self.capture:
            self.binding_prompt_drawn = True
