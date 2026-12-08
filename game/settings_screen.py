"""Settings presentation and input. The application applies and saves changes."""

from dataclasses import dataclass, replace
from enum import Enum, auto

import pygame

from .preferences import FRAME_RATES, RESERVED_KEYS, SCALES


CATEGORIES = ("Display", "Audio", "Accessibility", "Controls")
CONTROL_LABELS = {
    "up": "Move Up", "down": "Move Down", "left": "Previous Value", "right": "Next Value",
}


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
        self.open()
        path = theme.typography.font_file
        self.font_path = str(path) if path else None
        self.fonts = {}

    def open(self):
        self.category = "Display"
        self.focus = "fullscreen"
        self.capture = None
        self.conflict = None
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
        if self.category == "Controls":
            return [Option(name, label) for name, label in CONTROL_LABELS.items()]
        return []

    def geometry(self, size, preferences):
        narrow = size[0] < size[1] * 1.23
        width, height = (640, 720) if narrow else (1032, 606)
        scale = min(size[0] / (width + 24), size[1] / (height + 24),
                    1.15 * preferences.ui_scale / 100)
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
        rows = {
            option.name: pygame.Rect(content.x, content.y + index * 69, content.width, 57)
            for index, option in enumerate(self.options(preferences))
        }
        footer = {
            "reset": pygame.Rect(35, height - 79, 285, 48),
            "back": pygame.Rect(width - 193, height - 79, 155, 48),
        }
        return target, (width, height), tabs, content, rows, footer

    @staticmethod
    def choice_rect(row):
        width = min(251, int(row.width * 0.45))
        return pygame.Rect(row.right - width - 14, row.y + 8, width, row.height - 16)

    @staticmethod
    def value_label(option, preferences):
        if option.name in CONTROL_LABELS:
            return pygame.key.name(getattr(preferences.bindings, option.name)).title()
        value = getattr(preferences, option.name)
        if option.name == "fullscreen":
            return "Fullscreen" if value else "Windowed"
        if option.name == "window_size":
            return f"{value[0]} × {value[1]}"
        if option.name == "frame_rate":
            return f"{value} FPS"
        if option.name == "high_contrast":
            return "On" if value else "Off"
        return f"{value}%"

    def select_category(self, name):
        self.category = name
        self.focus = name
        self.notice = ""

    def reset(self, preferences):
        fields = {
            "Display": ("fullscreen", "window_size", "frame_rate"),
            "Accessibility": ("ui_scale", "text_scale", "high_contrast"),
            "Controls": ("bindings",),
        }.get(self.category, ())
        return replace(preferences, **{field: getattr(self.defaults, field) for field in fields})

    def activate(self, name, preferences, direction=1):
        if name in CATEGORIES:
            self.select_category(name)
            return None
        if name == "back":
            return Command.BACK
        if name == "reset":
            if self.category == "Display":
                return Command.RESET_DISPLAY
            return self.reset(preferences)
        for option in self.options(preferences):
            if option.name == name and option.enabled:
                if name in CONTROL_LABELS:
                    self.capture = name
                    self.notice = ""
                    return None
                current = getattr(preferences, name)
                index = option.values.index(current) if current in option.values else -1
                return replace(preferences, **{name: option.values[(index + direction) % len(option.values)]})
        return None

    def reset_available(self):
        return self.category != "Audio"

    @staticmethod
    def dialog_buttons(size):
        center = size[0] // 2
        y = size[1] // 2 + 28
        return (pygame.Rect(center - 217, y, 206, 49), pygame.Rect(center + 11, y, 206, 49))

    def dialog_input(self, event, point, size, bindings):
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_TAB, bindings.left, bindings.right):
                self.dialog_focus = 1 - self.dialog_focus
            if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                return (Command.KEEP, Command.REVERT)[self.dialog_focus]
            if event.key == pygame.K_ESCAPE:
                return Command.REVERT
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for rect, result in zip(self.dialog_buttons(size), (Command.KEEP, Command.REVERT)):
                if rect.collidepoint(point):
                    return result
        return None

    def handle(self, event, size, preferences, preview=False):
        target, logical_size, tabs, _, rows, footer = self.geometry(size, preferences)
        point = (0, 0)
        if hasattr(event, "pos"):
            point = ((event.pos[0] - target.x) * logical_size[0] / target.width,
                     (event.pos[1] - target.y) * logical_size[1] / target.height)
        if preview:
            return self.dialog_input(event, point, logical_size, preferences.bindings)
        if self.conflict:
            decision = self.dialog_input(event, point, logical_size, preferences.bindings)
            if decision is None:
                return None
            name, key, other = self.conflict
            self.conflict = None
            self.capture = None
            if decision is Command.KEEP:
                return replace(preferences, bindings=replace(
                    preferences.bindings, **{name: key, other: getattr(preferences.bindings, name)}
                ))
            return None
        if self.capture:
            if event.type != pygame.KEYDOWN:
                return None
            if event.key == pygame.K_ESCAPE:
                self.capture = None
                self.notice = ""
                return None
            if event.key in RESERVED_KEYS:
                self.notice = "Choose another key. Enter, Space, Tab, and Esc are reserved."
                return None
            for other in CONTROL_LABELS:
                if other != self.capture and event.key == getattr(preferences.bindings, other):
                    self.conflict = (self.capture, event.key, other)
                    self.open_dialog()
                    return None
            name, self.capture = self.capture, None
            self.notice = ""
            return replace(preferences, bindings=replace(preferences.bindings, **{name: event.key}))

        options = [option.name for option in self.options(preferences) if option.enabled]
        controls = options + (["reset"] if self.reset_available() else []) + ["back"]
        if event.type == pygame.KEYDOWN:
            key = event.key
            bindings = preferences.bindings
            if key == pygame.K_ESCAPE:
                return Command.BACK
            if key == pygame.K_TAB:
                targets = list(CATEGORIES) + controls
                direction = -1 if getattr(event, "mod", 0) & pygame.KMOD_SHIFT else 1
                self.focus = targets[(targets.index(self.focus) + direction) % len(targets)] if self.focus in targets else targets[0]
            elif self.focus in CATEGORIES and key in (bindings.up, bindings.down, bindings.left, bindings.right):
                direction = -1 if key in (bindings.up, bindings.left) else 1
                self.select_category(CATEGORIES[(CATEGORIES.index(self.focus) + direction) % len(CATEGORIES)])
            elif key in (bindings.up, bindings.down):
                index = controls.index(self.focus) if self.focus in controls else -1
                self.focus = controls[(index + (1 if key == bindings.down else -1)) % len(controls)]
            elif key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                if self.focus in CATEGORIES:
                    self.select_category(self.focus)
                    self.focus = next(
                        (option.name for option in self.options(preferences) if option.enabled), "back"
                    )
                else:
                    return self.activate(self.focus, preferences)
            elif key in (bindings.left, bindings.right) and self.focus in options:
                if self.category != "Controls":
                    return self.activate(self.focus, preferences, -1 if key == bindings.left else 1)
        elif event.type in (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN):
            for name, rect in (tabs | rows | footer).items():
                if not rect.collidepoint(point) or name not in (*CATEGORIES, *controls):
                    continue
                self.focus = name
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if name not in rows or self.choice_rect(rect).collidepoint(point):
                        direction = -1 if name in rows and point[0] < self.choice_rect(rect).centerx else 1
                        return self.activate(name, preferences, direction)
                break
        return None

    def draw(self, frame, preferences, seconds=None):
        theme = self.theme
        colors = theme.palette
        focus = theme.strong_focus if preferences.high_contrast else colors.focus_border
        target, size, tabs, content, rows, footer = self.geometry(frame.get_size(), preferences)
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
            if name == self.category or name == self.focus:
                box(rect, theme.settings_selected, focus if name == self.focus else colors.panel_border)
            text(name, theme.typography.button_size, rect.center, anchor="center", max_width=rect.width - 15)
        if size[0] > 640:
            pygame.draw.line(panel, colors.panel_border, (258, 120), (258, size[1] - 112), 2)
        text(self.category, 38, (content.x, content.y - 49), max_width=content.width)
        for option in self.options(preferences):
            row = rows[option.name]
            selection = self.choice_rect(row)
            box(row, theme.settings_row)
            text(option.label, theme.typography.button_size, (row.x + 16, row.centery), anchor="midleft",
                 max_width=selection.x - row.x - 29)
            label = self.value_label(option, preferences)
            if self.capture == option.name:
                label = "Press a key"
            if option.enabled:
                box(selection, colors.panel, focus if option.name == self.focus else colors.button_border)
            inset = 37 if option.values and option.enabled else 10
            text(label, 25, selection.center, anchor="center", max_width=selection.width - 2 * inset)
            if option.values and option.enabled:
                text("‹", 32, (selection.left + 19, selection.centery), anchor="center")
                text("›", 32, (selection.right - 19, selection.centery), anchor="center")

        notice = self.notice
        if self.category == "Audio":
            text("Audio controls will appear when the game has sound.", 25,
                 (content.x, content.y + 8), max_width=content.width)
        elif self.category == "Controls":
            notice = notice or "Enter / Space confirms · Esc goes back · Tab moves focus"
        elif self.category == "Display" and preferences.fullscreen:
            notice = notice or "Window size is available in Windowed mode."
        if notice:
            text(notice, 21, (content.x, size[1] - 134), max_width=content.width)

        pygame.draw.line(panel, colors.panel_border,
                         (35, size[1] - 105), (size[0] - 38, size[1] - 105), 2)
        for name, rect in footer.items():
            if name == "reset" and not self.reset_available():
                continue
            primary = name == "back"
            box(rect, colors.primary_button if primary else colors.button,
                focus if self.focus == name else colors.button_border)
            label = "Back" if primary else f"Restore {self.category} Defaults"
            text(label, 27, rect.center, colors.primary_text if primary else colors.button_text,
                 "center", rect.width - 20)
        if seconds is not None or self.conflict:
            shade = pygame.Surface(size, pygame.SRCALPHA)
            shade.fill((20, 14, 25, 145))
            panel.blit(shade, (0, 0))
            card = pygame.Rect(0, 0, 480, 190)
            card.center = (size[0] // 2, size[1] // 2)
            box(card, colors.panel, colors.panel_border)
            if seconds is not None:
                heading, message = "Keep these display settings?", f"Reverting in {seconds} seconds"
                labels = ("Keep Changes", "Revert")
            else:
                _, key, other = self.conflict
                heading, message = "This key is already assigned", f"{pygame.key.name(key).title()} controls {CONTROL_LABELS[other]}."
                labels = ("Swap Keys", "Cancel")
            text(heading, 34, (card.centerx, card.y + 43), anchor="center", max_width=430)
            text(message, 24, (card.centerx, card.y + 83), anchor="center", max_width=430)
            for index, (rect, label) in enumerate(zip(self.dialog_buttons(size), labels)):
                box(rect, colors.primary_button if index == 0 else colors.button,
                    focus if index == self.dialog_focus else colors.button_border)
                text(label, 26, rect.center, anchor="center", max_width=rect.width - 16)
        pygame.draw.rect(panel, colors.panel_border, panel.get_rect(),
                         width=max(1, theme.layout.panel_border_width), border_radius=theme.layout.panel_radius)
        corners = pygame.Surface(size, pygame.SRCALPHA)
        pygame.draw.rect(corners, (255, 255, 255, 255), corners.get_rect(),
                         border_radius=theme.layout.panel_radius)
        panel.blit(corners, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        frame.blit(pygame.transform.smoothscale(panel, target.size), target)
