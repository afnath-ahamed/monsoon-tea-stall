"""Draw the café preview at the window's current size."""

import pygame

from .config import PROJECT_ROOT
from .menu import fit_ui_scale


UPGRADES = (
    ("Hand Grinder", "Improve each brew", 180),
    ("Maple Awning", "Give the counter more shade", 460),
    ("Garden Bench", "Make room for two guests", 950),
    ("Ceramic Dripper", "Serve a specialty cup", 1800),
)


class CafeScene:
    def __init__(self, title, theme):
        self.title = title
        self.theme = theme
        font_file = theme.typography.font_file
        self.font_file = str(font_file) if font_file else None
        self.kiosk = pygame.image.load(PROJECT_ROOT / "assets" / "cafe-kiosk.png").convert()
        self.fonts = {}
        self.illustrations = {}

    def illustration(self, side):
        if side not in self.illustrations:
            image = pygame.transform.smoothscale(self.kiosk, (side, side)).convert_alpha()
            mask = pygame.Surface(image.get_size(), pygame.SRCALPHA)
            pygame.draw.rect(mask, (255, 255, 255, 255), mask.get_rect(), border_radius=24)
            image.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
            pygame.draw.rect(image, self.theme.palette.panel_border, image.get_rect(),
                             width=3, border_radius=24)
            self.illustrations[side] = image
        return self.illustrations[side]

    def draw(self, frame, viewport, preferences):
        if viewport.width < 1 or viewport.height < 1:
            return
        side = 420
        if viewport.width >= viewport.height * 1.18:
            side = 520
            artwork = pygame.Rect(420, 0, side, side)
            ledger = pygame.Rect(0, 0, 392, 520)
        else:
            artwork = pygame.Rect(0, 0, side, side)
            ledger = pygame.Rect(0, side + 20, side, 520)

        bounds = ledger.union(artwork)
        available = min(viewport.width / bounds.width, viewport.height / bounds.height)
        scale = fit_ui_scale(available, 1.3, preferences.ui_scale)
        target_size = tuple(max(1, round(dimension * scale)) for dimension in bounds.size)
        canvas = pygame.Surface(bounds.size, pygame.SRCALPHA)
        canvas.blit(self.illustration(side), artwork)
        self.draw_ledger(canvas.subsurface(ledger), preferences.text_scale)
        scaled = pygame.transform.smoothscale(canvas, target_size)
        frame.blit(scaled, scaled.get_rect(center=viewport.center))

    def draw_ledger(self, card, text_scale):
        theme = self.theme
        colors = theme.palette
        width = card.get_width()
        area = card.get_rect()

        def text(label, size, position, max_size, anchor="midleft", color=colors.heading_text):
            pixels = max(1, round(size * text_scale / 100))
            if pixels not in self.fonts:
                self.fonts[pixels] = pygame.font.Font(self.font_file, pixels)
            image = self.fonts[pixels].render(label, True, color)
            scale = min(1, max_size[0] / image.get_width(), max_size[1] / image.get_height())
            if scale < 1:
                image = pygame.transform.smoothscale(
                    image, (max(1, round(image.get_width() * scale)), max(1, round(image.get_height() * scale)))
                )
            card.blit(image, image.get_rect(**{anchor: position}))

        pygame.draw.rect(card, colors.panel, area, border_radius=24)
        pygame.draw.rect(card, colors.panel_border, area, width=2, border_radius=24)
        text(self.title, 42, (26, 58), (width - 52, 66))

        balance = pygame.Rect(24, 104, width - 48, 72)
        pygame.draw.rect(card, "#e3e8d9", balance, border_radius=14)
        text("Balance", 23, (39, balance.centery), (132, 36), color="#3e5143")
        text("¥80", 36, (width - 40, balance.centery), (132, 54), "midright", "#3e5143")

        text("Upgrades", 29, (26, 216), (width - 52, 42))
        for index, (name, description, price) in enumerate(UPGRADES):
            row = pygame.Rect(24, 246 + 63 * index, width - 48, 55)
            pygame.draw.rect(card, theme.settings_row, row, border_radius=12)
            text(name, 23, (38, row.y + 16), (width - 157, 27))
            text(description, 17, (38, row.y + 39), (width - 157, 20), color="#67554b")
            text(f"¥{price:,}", 22, (width - 38, row.centery), (92, 34), "midright")
