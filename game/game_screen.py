"""Compose the background, paper panel, and café preview."""

import pygame

from .cafe_preview import CafePreview


# Panel dimensions and offsets measured in the reference layout.
PANEL_SIZE = (1106, 723)
PANEL_BORDER = 6
PANEL_EDGE = "#080504"


def panel_geometry(size):
    width, height = size
    scale = min(width * 0.84 / PANEL_SIZE[0], height * 0.768 / PANEL_SIZE[1])
    panel = pygame.Rect(0, 0, round(PANEL_SIZE[0] * scale), round(PANEL_SIZE[1] * scale))
    panel.center = (width // 2 - round(5 * scale), height // 2 + round(11 * scale))
    return panel, scale


class GameScreen:
    def __init__(self, background, leaf_pattern, fit_background, title, theme):
        self.background = background
        # The reference zooms the paper pattern from the upper-left corner.
        paper_crop = tuple(max(1, round(dimension * 0.88)) for dimension in leaf_pattern.get_size())
        self.leaf_pattern = leaf_pattern.subsurface(pygame.Rect((0, 0), paper_crop))
        self.fit_background = fit_background
        content_size = tuple(dimension - 2 * PANEL_BORDER for dimension in PANEL_SIZE)
        self.preview = CafePreview(title, theme, fit_background, content_size)
        self.frame_key = None
        self.frame = None

    def draw(self, size, text_scale):
        if self.frame_key == (size, text_scale):
            return self.frame

        frame = self.fit_background(self.background, size)
        panel, scale = panel_geometry(size)
        border = max(1, round(PANEL_BORDER * scale))
        inner = panel.inflate(-2 * border, -2 * border)
        if inner.width > 0 and inner.height > 0:
            radius = round(22 * scale)
            shadow = round(15 * scale)
            pygame.draw.rect(frame, PANEL_EDGE, panel.move(shadow, shadow), border_radius=radius)
            pygame.draw.rect(frame, PANEL_EDGE, panel, border_radius=radius)

            paper = self.fit_background(self.leaf_pattern, inner.size).convert_alpha()
            contents = pygame.transform.smoothscale(self.preview.draw(text_scale), inner.size)
            paper.blit(contents, (0, 0))
            mask = pygame.Surface(inner.size, pygame.SRCALPHA)
            pygame.draw.rect(mask, "white", mask.get_rect(), border_radius=max(0, radius - border))
            paper.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
            frame.blit(paper, inner)

        self.frame = frame
        self.frame_key = (size, text_scale)
        return frame
