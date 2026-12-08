"""Responsive menu layout, drawing, and input shared by the game and starter."""

from enum import Enum, auto

import pygame


PANEL_SIZE = (460, 390)
INK = "#30273d"
CREAM = "#fff5e6"
AMBER = "#efb16a"


class Screen(Enum):
    TITLE = auto()
    SETTINGS = auto()
    GAME = auto()


class Action(Enum):
    START = auto()
    SETTINGS = auto()
    QUIT = auto()
    DISPLAY = auto()
    BACK = auto()


class Menu:
    def __init__(self, title, image, fit_background):
        self.title = title
        self.image = image
        self.fit_background = fit_background
        self.screen = Screen.TITLE
        self.focus = 0
        self.background = None
        self.heading_font = pygame.font.Font(None, 49)
        self.button_font = pygame.font.Font(None, 32)

    def show(self, screen):
        self.screen = screen
        self.focus = 0

    def buttons(self, fullscreen):
        if self.screen is Screen.TITLE:
            return [("Start Game", Action.START), ("Settings", Action.SETTINGS),
                    ("Quit", Action.QUIT)]
        if self.screen is Screen.SETTINGS:
            mode = "Fullscreen" if fullscreen else "Windowed"
            return [(f"Display · {mode}", Action.DISPLAY), ("Back", Action.BACK)]
        return [("Back to Title", Action.BACK)]

    def layout(self, size, fullscreen):
        scale = min(size[0] / 520, size[1] / 460, 1.15)
        logical_height = 324 if self.screen is Screen.SETTINGS else PANEL_SIZE[1]
        area = pygame.Rect(0, 0, max(1, round(PANEL_SIZE[0] * scale)),
                           max(1, round(logical_height * scale)))
        if self.screen is Screen.GAME:
            area.midbottom = (size[0] // 2, size[1] - round(16 * scale))
        else:
            area.center = (size[0] // 2, size[1] // 2)

        # Scale the same logical rectangles used for drawing and hit testing.
        buttons = []
        top = 324 if self.screen is Screen.GAME else 136
        for index, (label, action) in enumerate(self.buttons(fullscreen)):
            left, y = 76, top + index * 66
            x1 = round(left * area.width / PANEL_SIZE[0])
            x2 = round((left + 308) * area.width / PANEL_SIZE[0])
            y1 = round(y * area.height / logical_height)
            y2 = round((y + 52) * area.height / logical_height)
            buttons.append((label, action, pygame.Rect(x1, y1, x2 - x1, y2 - y1)))
        return area, buttons

    def handle(self, event, size, fullscreen):
        area, buttons = self.layout(size, fullscreen)
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_UP, pygame.K_DOWN):
                self.focus = (self.focus + (1 if event.key == pygame.K_DOWN else -1)) % len(buttons)
            elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                return buttons[self.focus][1]
            elif event.key == pygame.K_ESCAPE:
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

    def draw(self, size, fullscreen):
        if self.background is None or self.background.get_size() != size:
            self.background = self.fit_background(self.image, size)
        frame = self.background.copy()
        area, buttons = self.layout(size, fullscreen)
        panel = pygame.Surface(area.size, pygame.SRCALPHA)
        if self.screen is not Screen.GAME:
            border = max(1, round(area.width / 180))
            radius = max(1, round(area.width / 22))
            card = panel.get_rect().inflate(-2 * border, -2 * border)
            pygame.draw.rect(panel, "#fffaf0", card, border_radius=radius)
            pygame.draw.rect(panel, "#bc9980", card, width=border, border_radius=radius)
            heading = self.title if self.screen is Screen.TITLE else "Settings"
            heading_height = 0.21 if self.screen is Screen.TITLE else 0.25
            self.draw_scaled_text(panel, heading, self.heading_font,
                                  (area.width // 2, round(area.height * heading_height)),
                                  area.width * 0.84)

        for index, (label, _, rect) in enumerate(buttons):
            if not rect.width or not rect.height:
                continue
            primary = self.screen is Screen.TITLE and index == 0
            radius = max(1, rect.height // 4)
            pygame.draw.rect(panel, AMBER if primary else CREAM, rect, border_radius=radius)
            outline = "#a66238" if index == self.focus else "#ccb19a"
            width = max(1, rect.height // (17 if index == self.focus else 34))
            pygame.draw.rect(panel, outline, rect, width=width, border_radius=radius)
            self.draw_scaled_text(panel, label, self.button_font, rect.center, rect.width * 0.85)

        frame.blit(panel, area)
        return frame

    @staticmethod
    def draw_scaled_text(surface, text, font, center, max_width):
        label = font.render(text, True, INK)
        scale = min(surface.get_width() / PANEL_SIZE[0], max_width / max(1, label.get_width()))
        size = (max(1, round(label.get_width() * scale)), max(1, round(label.get_height() * scale)))
        label = pygame.transform.smoothscale(label, size)
        surface.blit(label, label.get_rect(center=center))
