"""Compose the background, paper panel, and café preview."""

import pygame

from .cafe_preview import CafePreview
from ..economy import EARNING_POP_TIME, TIP_BOUNCE, TIP_FLIGHT, CafeEconomy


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
        self.scaled_scene = None
        self.upgrade_base = None
        self.upgrade_target = None
        self.content_area = pygame.Rect(0, 0, 0, 0)
        self.economy = CafeEconomy()
        self.drawn_upgrades = None
        self.drawn_tip = None

    def start(self, now, economy=None):
        self.economy = CafeEconomy(now) if economy is None else economy
        self.drawn_upgrades = None
        self.drawn_tip = None
        self.preview.leaves.start(now)
        self.preview.blink.start(now)
        self.preview.reaction_started = None
        self.preview.reaction_age = 300

    def click(self, position, size, text_scale, now):
        if self.frame_key is None or self.frame_key[0] != size:
            self.build_frame(size, text_scale)
        upgrades = self.drawn_upgrades
        if upgrades is None:
            upgrades = self.economy.visible_upgrades()
        row = self.upgrade_at(position, self.content_area, upgrades)
        if row is not None:
            if self.economy.buy(upgrades[row][1], now):
                return "purchase"
            return None
        if self.scene_base is None or not self.scene_area.collidepoint(position):
            return
        point = (
            (position[0] - self.scene_area.x) * self.preview.scene_area.width / self.scene_area.width,
            (position[1] - self.scene_area.y) * self.preview.scene_area.height / self.scene_area.height,
        )
        if self.drawn_tip is not None:
            started, coin = self.drawn_tip
            if started == self.economy.tip_started and coin.inflate(10, 10).collidepoint(point):
                if self.economy.collect_tip(now):
                    self.drawn_tip = None
                    return "tip"
                return None
        started = self.preview.reaction_started
        if self.preview.barista_hitbox.collidepoint(point) and (started is None or now - started >= 350):
            self.preview.reaction_started = now
            self.preview.reaction_age = 0

    def advance(self, now):
        previous_sale = self.economy.last_sale
        sale_changed = self.economy.advance(now)
        leaves = self.preview.leaves
        sale_animating = previous_sale is not None and leaves.now - previous_sale[0] < EARNING_POP_TIME
        tip = self.economy.tip_started
        tip_animating = (
            (tip is not None and leaves.now - tip < TIP_FLIGHT + TIP_BOUNCE)
            or (self.economy.last_tip is not None and leaves.now - self.economy.last_tip[0] < EARNING_POP_TIME)
        )
        was_visible = bool(leaves.leaves)
        leaves.update(now)
        blink_changed = self.preview.blink.advance(now)
        reacting = self.preview.reaction_age < 300
        if self.preview.reaction_started is not None:
            self.preview.reaction_age = now - self.preview.reaction_started
        return was_visible or bool(leaves.leaves) or blink_changed or reacting or sale_changed or sale_animating or tip_animating

    def upgrade_at(self, position, area, upgrades):
        if position is None or not area.collidepoint(position):
            return None
        width, height = self.preview.size
        point = ((position[0] - area.x) * width / area.width,
                 (position[1] - area.y) * height / area.height)
        for index, _ in enumerate(upgrades):
            if self.preview.upgrade_row(index).collidepoint(point):
                return index
        return None

    def cache_key(self, size, text_scale, hover, high_contrast):
        return size, text_scale, self.economy.balance, frozenset(self.economy.purchased.items()), hover, high_contrast

    def draw(self, size, text_scale, pointer=None, high_contrast=False):
        panel, scale = panel_geometry(size)
        border = max(1, round(PANEL_BORDER * scale))
        upgrades = self.economy.visible_upgrades()
        hover = self.upgrade_at(pointer, panel.inflate(-2 * border, -2 * border), upgrades)
        key = self.cache_key(size, text_scale, hover, high_contrast)
        if self.frame_key is None or self.frame_key[:2] != (size, text_scale):
            self.build_frame(size, text_scale, hover, high_contrast)
        elif self.frame_key != key:
            self.refresh_upgrades(text_scale, hover, high_contrast)
            self.frame_key = key
        self.drawn_tip = None
        if self.scene_base is not None:
            scene = self.preview.draw_scene(self.economy)
            if self.scaled_scene is None or self.scaled_scene.get_size() != self.scene_area.size:
                self.scaled_scene = pygame.transform.smoothscale(scene, self.scene_area.size)
            else:
                pygame.transform.smoothscale(scene, self.scene_area.size, self.scaled_scene)
            self.frame.blit(self.scene_base, self.scene_area)
            self.frame.blit(self.scaled_scene, self.scene_area)
            if self.preview.drawn_tip_rect is not None:
                self.drawn_tip = self.economy.tip_started, self.preview.drawn_tip_rect
        # The next input batch should use the order the player just saw.
        self.drawn_upgrades = upgrades
        return self.frame

    def build_frame(self, size, text_scale, hover=None, high_contrast=False):
        frame = self.fit_background(self.background, size)
        self.scene_base = None
        self.upgrade_base = None
        panel, scale = panel_geometry(size)
        border = max(1, round(PANEL_BORDER * scale))
        inner = panel.inflate(-2 * border, -2 * border)
        self.content_area = inner
        if inner.width > 0 and inner.height > 0:
            radius = round(22 * scale)
            shadow = round(15 * scale)
            pygame.draw.rect(frame, PANEL_EDGE, panel.move(shadow, shadow), border_radius=radius)
            pygame.draw.rect(frame, PANEL_EDGE, panel, border_radius=radius)

            paper = self.fit_background(self.leaf_pattern, inner.size).convert_alpha()
            self.upgrade_target = self.scale_area(self.preview.upgrade_area, inner)
            if self.upgrade_target.width and self.upgrade_target.height:
                self.upgrade_base = paper.subsurface(self.upgrade_target.move(-inner.x, -inner.y)).copy()
            contents = pygame.transform.smoothscale(
                self.preview.draw(text_scale, self.economy, hover, high_contrast), inner.size,
            )
            paper.blit(contents, (0, 0))
            mask = pygame.Surface(inner.size, pygame.SRCALPHA)
            pygame.draw.rect(mask, "white", mask.get_rect(), border_radius=max(0, radius - border))
            paper.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
            frame.blit(paper, inner)

            self.scene_area = self.scale_area(self.preview.scene_area, inner)
            if self.scene_area.width > 0 and self.scene_area.height > 0:
                self.scene_base = frame.subsurface(self.scene_area).copy()

        self.frame = frame
        self.refresh_upgrades(text_scale, hover, high_contrast)
        self.frame_key = self.cache_key(size, text_scale, hover, high_contrast)

    def scale_area(self, source, inner):
        width, height = self.preview.size
        left = round(source.left * inner.width / width)
        right = round(source.right * inner.width / width)
        top = round(source.top * inner.height / height)
        bottom = round(source.bottom * inner.height / height)
        return pygame.Rect(inner.x + left, inner.y + top, right - left, bottom - top)

    def refresh_upgrades(self, text_scale, hover, high_contrast):
        if self.upgrade_base is None:
            return
        layer = self.preview.draw(text_scale, self.economy, hover, high_contrast)
        panel = pygame.transform.smoothscale(layer.subsurface(self.preview.upgrade_area), self.upgrade_target.size)
        self.frame.blit(self.upgrade_base, self.upgrade_target)
        self.frame.blit(panel, self.upgrade_target)
