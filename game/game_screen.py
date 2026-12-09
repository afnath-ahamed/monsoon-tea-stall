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
        self.scene_area = pygame.Rect(0, 0, 0, 0)
        self.scene_base = None

    def start(self, now):
        self.preview.leaves.start(now)
        self.preview.blink.start(now)
        self.preview.reaction_started = None
        self.preview.reaction_age = 300

    def click(self, position, size, text_scale, now):
        if self.frame_key != (size, text_scale):
            self.build_frame(size, text_scale)
        if self.scene_base is None or not self.scene_area.collidepoint(position):
            return
        point = (
            (position[0] - self.scene_area.x) * self.preview.scene_area.width / self.scene_area.width,
            (position[1] - self.scene_area.y) * self.preview.scene_area.height / self.scene_area.height,
        )
        started = self.preview.reaction_started
        if self.preview.barista_hitbox.collidepoint(point) and (started is None or now - started >= 350):
            self.preview.reaction_started = now
            self.preview.reaction_age = 0

    def advance(self, now):
        leaves = self.preview.leaves
        was_visible = bool(leaves.leaves)
        leaves.update(now)
        blink_changed = self.preview.blink.advance(now)
        reacting = self.preview.reaction_age < 300
        if self.preview.reaction_started is not None:
            self.preview.reaction_age = now - self.preview.reaction_started
        return was_visible or bool(leaves.leaves) or blink_changed or reacting

    def draw(self, size, text_scale):
        if self.frame_key != (size, text_scale):
            self.build_frame(size, text_scale)
        if self.scene_base is not None:
            scene = pygame.transform.smoothscale(self.preview.draw_scene(), self.scene_area.size)
            self.frame.blit(self.scene_base, self.scene_area)
            self.frame.blit(scene, self.scene_area)
        return self.frame

    def build_frame(self, size, text_scale):
        frame = self.fit_background(self.background, size)
        self.scene_base = None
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

            source = self.preview.scene_area
            width, height = self.preview.size
            left = round(source.left * inner.width / width)
            right = round(source.right * inner.width / width)
            top = round(source.top * inner.height / height)
            bottom = round(source.bottom * inner.height / height)
            self.scene_area = pygame.Rect(inner.x + left, inner.y + top, right - left, bottom - top)
            if self.scene_area.width > 0 and self.scene_area.height > 0:
                self.scene_base = frame.subsurface(self.scene_area).copy()

        self.frame = frame
        self.frame_key = (size, text_scale)
