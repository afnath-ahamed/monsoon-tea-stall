"""Responsive menu layout, drawing, and input shared by the game and starter."""

from enum import Enum, auto

import pygame

from ..preferences import Preferences, SCALES


def fit_ui_scale(available, preferred, percent):
    # Keep room for the largest preference so each step visibly changes the UI.
    base = min(preferred, available * 100 / max(SCALES))
    return base * percent / 100


class Screen(Enum):
    TITLE = auto()
    SETTINGS = auto()
    GAME = auto()
    PAUSED = auto()
    CONFIRM_NEW_GAME = auto()


class Action(Enum):
    START = auto()
    SETTINGS = auto()
    QUIT = auto()
    BACK = auto()
    CONTINUE = auto()
    REPLACE_SAVE = auto()
    RESUME = auto()
    SAVE_AND_TITLE = auto()


class Menu:
    def __init__(self, title, image, fit_background, theme):
        self.title = title
        self.image = image
        self.fit_background = fit_background
        self.theme = theme
        self.preferences = Preferences()
        self.screen = Screen.TITLE
        self.focus = 0
        self.background = None
        self.has_progress = False
        self.notice = ""
        typography = theme.typography
        font_file = str(typography.font_file) if typography.font_file else None
        self.heading_font = pygame.font.Font(font_file, typography.heading_size)
        self.button_font = pygame.font.Font(font_file, typography.button_size)

    def show(self, screen):
        self.screen = screen
        self.focus = 0

    def use_preferences(self, preferences):
        if self.preferences.text_scale != preferences.text_scale:
            typography = self.theme.typography
            font_file = str(typography.font_file) if typography.font_file else None
            scale = preferences.text_scale / 100
            self.heading_font = pygame.font.Font(font_file, round(typography.heading_size * scale))
            self.button_font = pygame.font.Font(font_file, round(typography.button_size * scale))
        self.preferences = preferences

    def buttons(self, fullscreen):
        if self.screen is Screen.TITLE:
            buttons = [("New Game", Action.START), ("Settings", Action.SETTINGS),
                       ("Quit", Action.QUIT)]
            if self.has_progress:
                buttons.insert(0, ("Continue", Action.CONTINUE))
            return buttons
        if self.screen is Screen.CONFIRM_NEW_GAME:
            return [("Cancel", Action.BACK), ("Replace Save", Action.REPLACE_SAVE)]
        if self.screen is Screen.PAUSED:
            return [("Resume", Action.RESUME), ("Settings", Action.SETTINGS),
                    ("Save & Main Menu", Action.SAVE_AND_TITLE)]
        return [("Back to Title", Action.BACK)]

    def layout(self, size, fullscreen):
        style = self.theme.layout
        entries = self.buttons(fullscreen)
        logical_height = style.settings_height if self.screen is Screen.SETTINGS else style.title_height
        top = style.button_top
        if self.screen is Screen.CONFIRM_NEW_GAME:
            # Keep Replace Save below the New Game button position.
            top += style.button_height + style.button_gap
        if self.screen is not Screen.GAME:
            last_button_bottom = top + len(entries) * style.button_height + (len(entries) - 1) * style.button_gap
            footer_space = 42 + style.panel_border_width
            logical_height = max(logical_height, last_button_bottom + footer_space)
        available = min(
            size[0] / (style.panel_width + 2 * style.horizontal_margin),
            size[1] / (max(logical_height, style.title_height, style.settings_height) + 2 * style.vertical_margin),
        )
        scale = fit_ui_scale(available, style.max_scale, self.preferences.ui_scale)
        area = pygame.Rect(0, 0, max(1, round(style.panel_width * scale)),
                           max(1, round(logical_height * scale)))
        if self.screen is Screen.GAME:
            area.midbottom = (size[0] // 2, size[1] - round(style.game_bottom_margin * scale))
        else:
            area.center = (size[0] // 2, size[1] // 2)

        # Scale the same logical rectangles used for drawing and hit testing.
        scale_x = area.width / style.panel_width
        scale_y = area.height / logical_height
        buttons = []
        if self.screen is Screen.GAME:
            top = logical_height - style.game_button_bottom - style.button_height
        left = (style.panel_width - style.button_width) // 2
        for index, (label, action) in enumerate(entries):
            y = top + index * (style.button_height + style.button_gap)
            x1 = round(left * scale_x)
            x2 = round((left + style.button_width) * scale_x)
            y1 = round(y * scale_y)
            y2 = round((y + style.button_height) * scale_y)
            buttons.append((label, action, pygame.Rect(x1, y1, x2 - x1, y2 - y1)))
        return area, buttons

    def handle(self, event, size, fullscreen):
        area, buttons = self.layout(size, fullscreen)
        if event.type == pygame.KEYDOWN:
            bindings = self.preferences.bindings
            if bindings.matches("up", event.key) or bindings.matches("down", event.key):
                self.focus = (self.focus + (1 if bindings.matches("down", event.key) else -1)) % len(buttons)
            elif bindings.matches("confirm", event.key):
                return buttons[self.focus][1]
            elif bindings.matches("back", event.key):
                return Action.QUIT if self.screen is Screen.TITLE else Action.BACK
        elif event.type == pygame.MOUSEMOTION or (
            event.type == pygame.MOUSEBUTTONDOWN and event.button == 1
        ):
            x, y = event.pos
            for index, (_, action, rect) in enumerate(buttons):
                if rect.collidepoint(x - area.x, y - area.y):
                    self.focus = index
                    if event.type == pygame.MOUSEBUTTONDOWN:
                        return action
                    break
        return None

    def background_frame(self, size):
        if self.background is None or self.background.get_size() != size:
            self.background = self.fit_background(self.image, size)
        return self.background.copy()

    def draw(self, size, fullscreen, frame=None):
        if frame is None:
            frame = self.background_frame(size)
        area, buttons = self.layout(size, fullscreen)
        style = self.theme.layout
        palette = self.theme.palette
        scale = area.width / style.panel_width
        panel = pygame.Surface(area.size, pygame.SRCALPHA)
        if self.screen is not Screen.GAME:
            border = round(style.panel_border_width * scale)
            radius = round(style.panel_radius * scale)
            card = panel.get_rect().inflate(-2 * border, -2 * border)
            pygame.draw.rect(panel, palette.panel, card, border_radius=radius)
            if border:
                pygame.draw.rect(panel, palette.panel_border, card, width=border, border_radius=radius)
            heading = "Replace saved café?" if self.screen is Screen.CONFIRM_NEW_GAME else self.title
            if self.screen is Screen.PAUSED:
                heading = "Paused"
            self.draw_scaled_text(
                panel, heading, self.heading_font, palette.heading_text,
                (area.width // 2, round(style.heading_y * scale)), area.width * 0.84, scale,
            )
            notice = self.notice
            if self.screen is Screen.CONFIRM_NEW_GAME:
                notice = "New Game will erase your saved café progress."
            if notice:
                notice_scale = min(0.76, 32 / self.button_font.get_height()) * scale
                self.draw_scaled_text(
                    panel, notice, self.button_font, palette.heading_text,
                    (area.width // 2, area.height - round((21 + style.panel_border_width) * scale)),
                    area.width * 0.86, notice_scale,
                )

        for index, (label, _, rect) in enumerate(buttons):
            if not rect.width or not rect.height:
                continue
            primary = self.screen in (Screen.TITLE, Screen.PAUSED) and index == 0
            focused = index == self.focus
            radius = round(style.button_radius * scale)
            fill = palette.primary_button if primary else palette.button
            pygame.draw.rect(panel, fill, rect, border_radius=radius)
            outline = palette.focus_border if focused else palette.button_border
            if focused and self.preferences.high_contrast:
                outline = self.theme.strong_focus
            logical_width = style.focus_border_width if focused else style.button_border_width
            width = round(logical_width * scale)
            if width:
                pygame.draw.rect(panel, outline, rect, width=width, border_radius=radius)
            text_color = palette.primary_text if primary else palette.button_text
            self.draw_scaled_text(panel, label, self.button_font, text_color,
                                  rect.center, rect.width * 0.85, scale)

        frame.blit(panel, area)
        return frame

    @staticmethod
    def draw_scaled_text(surface, text, font, color, center, max_width, scale):
        label = font.render(text, True, color)
        scale = min(scale, max_width / max(1, label.get_width()))
        size = (max(1, round(label.get_width() * scale)), max(1, round(label.get_height() * scale)))
        label = pygame.transform.smoothscale(label, size)
        surface.blit(label, label.get_rect(center=center))
