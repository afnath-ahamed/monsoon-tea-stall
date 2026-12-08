"""Draw the static café preview in panel-relative coordinates."""

import pygame

from .config import PROJECT_ROOT


TITLE_FONT = PROJECT_ROOT / "assets" / "Fredoka-Bold.ttf"
TITLE_COLOR = "#2e1524"


UPGRADES = (
    ("Hand Mill", "Grind beans fresh for each cup", 180),
    ("Linen Awning", "Shade the serving counter", 440),
    ("Garden Bench", "Add a seat by the maples", 900),
    ("Ceramic Dripper", "Offer a slow-brew coffee", 1850),
    ("Stone Lantern", "Light the garden path", 3000),
)


class CafePreview:
    def __init__(self, title, theme, fit_background, size):
        self.title = title
        self.theme = theme
        self.size = size
        self.scene_rect = pygame.Rect(515, 26, 553, 659)
        self.art = fit_background(
            pygame.image.load(PROJECT_ROOT / "assets" / "autumn-kiosk.png").convert(),
            self.scene_rect.inflate(-10, -10).size,
        ).convert_alpha()
        mask = pygame.Surface(self.art.get_size(), pygame.SRCALPHA)
        pygame.draw.rect(mask, "white", mask.get_rect(), border_radius=18)
        self.art.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        self.fonts = {}
        self.layer = None
        self.text_scale = None

    def draw(self, text_scale):
        if self.layer is not None and self.text_scale == text_scale:
            return self.layer

        layer = pygame.Surface(self.size, pygame.SRCALPHA)
        colors = self.theme.palette
        font_file = self.theme.typography.font_file

        def text(label, size, rect, color=colors.heading_text, *, right=False, font_path=font_file):
            pixels = round(size * text_scale / 100)
            key = pixels, font_path
            if key not in self.fonts:
                self.fonts[key] = pygame.font.Font(str(font_path) if font_path else None, pixels)
            rendered = self.fonts[key].render(label, True, color)
            fit = min(1, rect.width / max(1, rendered.get_width()), rect.height / rendered.get_height())
            if fit < 1:
                size = (max(1, round(rendered.get_width() * fit)), max(1, round(rendered.get_height() * fit)))
                rendered = pygame.transform.smoothscale(rendered, size)
            anchor = {"midright": rect.midright} if right else {"midleft": rect.midleft}
            bounds = rendered.get_rect(**anchor)
            layer.blit(rendered, bounds)
            return bounds

        first_line, _, last_word = self.title.rpartition(" ")
        title = text(first_line or last_word, 67, pygame.Rect(37, 22, 355, 66), TITLE_COLOR, font_path=TITLE_FONT)
        if first_line:
            text(last_word, 67, pygame.Rect(37, 75, 355, 66), TITLE_COLOR, font_path=TITLE_FONT)
        self.draw_sign(layer, title.right + 15)

        list_area = pygame.Rect(35, 160, 441, 440)
        pygame.draw.rect(layer, colors.panel, list_area, border_radius=19)
        pygame.draw.rect(layer, colors.panel_border, list_area, width=2, border_radius=19)
        text("Upgrades", 40, pygame.Rect(57, 177, 360, 45))
        for index, (name, description, price) in enumerate(UPGRADES):
            row = pygame.Rect(55, 235 + 67 * index, 401, 58)
            pygame.draw.rect(layer, self.theme.settings_row, row, border_radius=10)
            text(name, 27, pygame.Rect(69, row.top + 3, 255, 28))
            text(description, 20, pygame.Rect(69, row.top + 32, 255, 22), color="#69574e")
            text(f"¥{price:,}", 28, pygame.Rect(334, row.top + 8, 108, 42), right=True)

        balance = pygame.Rect(35, 623, 441, 61)
        pygame.draw.rect(layer, "#4b303b", balance, border_radius=12)
        text("Balance", 25, pygame.Rect(55, 630, 191, 47), "#fff1d9")
        text("¥80", 42, pygame.Rect(262, 628, 194, 50), "#fff1d9", right=True)

        pygame.draw.rect(layer, colors.panel_border, self.scene_rect.inflate(12, 12), border_radius=27)
        pygame.draw.rect(layer, "#4b303b", self.scene_rect, border_radius=23)
        layer.blit(self.art, self.scene_rect.inflate(-10, -10))
        self.layer = layer
        self.text_scale = text_scale
        return layer

    @staticmethod
    def draw_sign(layer, x):
        ink = "#4b303b"
        cream = "#fff1d9"
        post = pygame.Rect(x, 16, 11, 126)
        pygame.draw.rect(layer, "#bf8661", post, border_radius=5)
        pygame.draw.rect(layer, ink, post, width=3, border_radius=5)
        pygame.draw.line(layer, ink, (post.centerx, 36), (x + 52, 36), 5)
        pygame.draw.line(layer, ink, (post.centerx, 114), (x + 52, 114), 5)
        board = pygame.Rect(x + 15, 27, 45, 96)
        pygame.draw.rect(layer, "#be4030", board, border_radius=7)
        pygame.draw.rect(layer, ink, board, width=3, border_radius=7)
        pygame.draw.polygon(layer, cream, ((x + 26, 68), (x + 29, 55), (x + 39, 48),
                                          (x + 50, 45), (x + 46, 58), (x + 35, 68)))
        pygame.draw.line(layer, cream, (x + 25, 73), (x + 40, 56), 2)
        pygame.draw.arc(layer, cream, (x + 42, 89, 10, 12), -1.55, 1.6, 2)
        pygame.draw.rect(layer, cream, (x + 26, 87, 19, 15), border_bottom_left_radius=5,
                         border_bottom_right_radius=5)
        pygame.draw.line(layer, cream, (x + 25, 106), (x + 48, 106), 2)
