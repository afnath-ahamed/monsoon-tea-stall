"""Time-based leaf animation in the café scene's logical coordinates."""

from dataclasses import dataclass, replace
import logging
from math import pi, sin
from random import Random

import pygame

from ..artwork import ArtworkError, load_artwork


RED_LEAF = 0
ORANGE_LEAF = 1
SIDE_CLEARANCE = 30  # Room for a fully rotated leaf on either side of its center.
SETTLE_TIME = 260
CONTACT_TILT = 0.58


def opaque_row_center(sprite, y):
    pixels = [x for x in range(sprite.get_width()) if sprite.get_at((x, y)).a >= 24]
    return (pixels[0] + pixels[-1]) / 2


@dataclass(frozen=True)
class Leaf:
    sprite: int
    lane: int
    born: int
    fall_time: int
    rest_time: int
    size: int
    landing_x: float
    landing_y: float
    x_bounds: tuple[float, float]
    breeze: float
    sway: float
    rhythm: float
    phase: float
    tilt: float
    landing_angle: float
    disappear_at: int | None = None
    gust_start: float = 0.0
    resting_angle: float = 0.0

    @property
    def expires_at(self):
        if self.disappear_at is not None:
            return self.disappear_at
        return self.born + self.fall_time + self.rest_time

    def pose(self, now):
        age = now - self.born
        progress = min(1, age / self.fall_time)
        flutter = sin(progress * self.rhythm + self.phase)
        if self.sprite == RED_LEAF:
            drift = self.breeze * (1 - progress)
            angle = self.landing_angle + flutter * self.tilt * (1 - progress)
            width_scale = 1.0
        else:
            gust_progress = max(0, min(1, (progress - self.gust_start) / 0.28))
            drift = self.breeze * sin(pi * gust_progress)**2
            angle = self.landing_angle * CONTACT_TILT * progress**3 + flutter * self.tilt * (1 - progress)
            if progress == 1:
                tip = min(1, (age - self.fall_time) / SETTLE_TIME)
                angle += (self.resting_angle - angle) * tip**2 * (3 - 2 * tip)
            width_scale = 1 - 0.38 * flutter**2 * sin(pi * progress)

        left, right = self.x_bounds
        x = min(right, max(left, self.landing_x + drift))
        sway = min(self.sway, x - left, right - x)
        x += sway * sin(pi * progress) * flutter
        # Keep a steady fall and ease into the landing over the last few moments.
        fall = progress + progress**8 * (1 - progress)
        y = -24 + (self.landing_y + 24) * fall
        fade_time = self.born + self.fall_time + self.rest_time - 800
        opacity = max(0, 255 - round(255 * max(0, now - fade_time) / 800))
        return (round(x), round(y)), angle, opacity, width_scale


class FallingLeaves:
    def __init__(self, size, foreground, *, landing_line, stall, random=None):
        self.width, self.height = size
        self.foreground = foreground
        self.foreground_top = foreground.get_bounding_rects()[0].top
        self.landing_line = landing_line
        self.random = Random() if random is None else random
        self.sprites = []
        for color in ("red", "orange"):
            filename = f"cafe/effects/cafe-leaf-{color}.png"
            try:
                image = load_artwork(filename)
                bounds = image.get_bounding_rect(min_alpha=24)
                if not bounds.width or not bounds.height:
                    raise ArtworkError(f"assets/{filename} has no visible pixels.")
            except ArtworkError as error:
                logging.getLogger(__name__).warning("%s Using a leaf placeholder.", error)
                image = pygame.Surface((40, 48), pygame.SRCALPHA)
                pygame.draw.polygon(image, "#f39122" if color == "orange" else "#8a193b",
                                    [(4, 36), (7, 14), (18, 20), (25, 2), (31, 19), (38, 16), (33, 35), (12, 45)])
                bounds = image.get_bounding_rect()
            target = bounds.fit(pygame.Rect(0, 0, 64, 64))
            self.sprites.append(pygame.transform.smoothscale(image.subsurface(bounds), target.size))
        orange = self.sprites[ORANGE_LEAF]
        bounds = orange.get_bounding_rect(min_alpha=24)
        stem = pygame.Vector2(opaque_row_center(orange, bounds.bottom - 1), bounds.bottom - 1)
        blade = pygame.Vector2(opaque_row_center(orange, bounds.top), bounds.top)
        self.orange_stem = stem - pygame.Vector2(orange.get_rect().center)
        # In screen coordinates this rotation makes the stem-to-blade axis level.
        self.orange_resting_angle = pygame.Vector2(1, 0).angle_to(blade - stem)
        orange_bounds = (SIDE_CLEARANCE, self.width - SIDE_CLEARANCE)
        self.orange_lanes = tuple((44 + i * (self.width - 88) / 7, orange_bounds) for i in range(8))
        side_bounds = (
            (SIDE_CLEARANCE, stall.left - SIDE_CLEARANCE),
            (stall.right + SIDE_CLEARANCE, self.width - SIDE_CLEARANCE),
        )
        self.red_lanes = tuple((left + (right - left) * fraction, (left, right))
                               for left, right in side_bounds for fraction in (0.27, 0.73))
        self.leaves = []
        self.colors = []
        self.next_spawn = 0
        self.now = 0

    def start(self, now):
        self.leaves.clear()
        self.colors.clear()
        self.now = now
        self.next_spawn = now + 200

    def update(self, now):
        self.now = now
        # Discard expired animation after a long pause instead of replaying a burst.
        if now - self.next_spawn > 15_000:
            self.start(now)
        while self.next_spawn <= now:
            self.expire(self.next_spawn)
            self.spawn(self.next_spawn)
            self.next_spawn += self.random.randint(1000, 2000)
        self.expire(now)

    def expire(self, now):
        self.leaves = [leaf for leaf in self.leaves if now < leaf.expires_at]

    def spawn(self, now):
        rng = self.random
        if not self.colors:
            self.colors = [RED_LEAF, ORANGE_LEAF]
            rng.shuffle(self.colors)
        red = self.colors[-1] == RED_LEAF
        lanes = enumerate(self.red_lanes, start=len(self.orange_lanes)) if red else enumerate(self.orange_lanes)
        occupied = {leaf.lane for leaf in self.leaves}
        free = [candidate for candidate in lanes if candidate[0] not in occupied]
        if not free:
            return
        lane, (center, (left, right)) = rng.choice(free)
        x = center + rng.uniform(-7, 7)
        leaf = Leaf(
            sprite=self.colors.pop(),
            lane=lane,
            born=now,
            fall_time=rng.randint(4000, 5900),
            rest_time=rng.randint(3000, 4700),
            size=rng.randint(26, 41),
            landing_x=x,
            landing_y=self.height - rng.uniform(29, 49),
            x_bounds=(left, right),
            breeze=rng.uniform(max(-86, left - x), min(86, right - x)),
            sway=rng.uniform(24, 49),
            rhythm=rng.uniform(8, 15),
            phase=rng.uniform(0, 2 * pi),
            tilt=rng.uniform(35, 70),
            landing_angle=rng.choice((-1, 1)) * rng.uniform(55, 105),
        )
        if red:
            leaf = replace(leaf, disappear_at=self.first_contact(leaf))
        else:
            leaf = replace(
                leaf, breeze=leaf.breeze * 0.16, sway=leaf.sway * 0.20,
                tilt=leaf.tilt * 0.30, landing_angle=-abs(leaf.landing_angle) * 0.34,
                resting_angle=self.orange_resting_angle,
                gust_start=rng.uniform(0.23, 0.53),
            )
            sprite = self.rotated_sprite(leaf, leaf.landing_angle * CONTACT_TILT)
            bottom_from_center = sprite.get_bounding_rect(min_alpha=24).bottom - sprite.get_height() // 2
            leaf = replace(leaf, landing_y=self.landing_line - bottom_from_center)
        self.leaves.append(leaf)

    def first_contact(self, leaf):
        # Resolve contact on a fixed time grid so it does not depend on the
        # render rate. Refine the final interval to the first touching millisecond.
        for now in range(leaf.born, leaf.born + leaf.fall_time + 1, 8):
            if self.touches_foreground(leaf, now):
                return next(time for time in range(max(leaf.born, now - 7), now + 1)
                            if self.touches_foreground(leaf, time))
        return leaf.born + leaf.fall_time

    def rotated_sprite(self, leaf, angle, width_scale=1.0):
        sprite = self.sprites[leaf.sprite]
        if width_scale < 1:
            size = (round(sprite.get_width() * width_scale), sprite.get_height())
            sprite = pygame.transform.smoothscale(sprite, size)
        return pygame.transform.rotozoom(sprite, angle, leaf.size / 64)

    def touches_foreground(self, leaf, now):
        position, angle, _, _ = leaf.pose(now)
        if position[1] + leaf.size < self.foreground_top:
            return False
        sprite = self.rotated_sprite(leaf, angle)
        rect = sprite.get_rect(center=position)
        return self.foreground.overlap(pygame.mask.from_surface(sprite), rect.topleft) is not None

    def render_leaf(self, leaf, now):
        position, angle, opacity, width_scale = leaf.pose(now)
        sprite = self.rotated_sprite(leaf, angle, width_scale)
        rect = sprite.get_rect(center=position)
        landed = now >= leaf.born + leaf.fall_time
        if leaf.sprite != RED_LEAF and (landed or rect.bottom >= self.landing_line):
            if landed:
                # Pin the contact point horizontally and keep the visible edge on the strip.
                start = self.orange_stem.rotate(-leaf.landing_angle * CONTACT_TILT)
                current = self.orange_stem.rotate(-angle)
                rect.x += round((start.x - current.x) * leaf.size / 64)
            bottom = rect.top + sprite.get_bounding_rect(min_alpha=24).bottom
            distance = self.landing_line - bottom
            if distance < 0 or landed:
                rect.y += distance
        if opacity < 255:
            sprite.set_alpha(opacity)
        return sprite, rect

    def draw(self, scene):
        for leaf in self.leaves:
            scene.blit(*self.render_leaf(leaf, self.now))
