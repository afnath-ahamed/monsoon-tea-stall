"""Time-based leaf animation in the café scene's logical coordinates."""

from dataclasses import dataclass, replace
from math import pi, sin
from random import Random

import pygame

from .config import PROJECT_ROOT


RED_LEAF = 0
SIDE_CLEARANCE = 30  # Room for a fully rotated leaf on either side of its center.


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

    @property
    def expires_at(self):
        if self.disappear_at is not None:
            return self.disappear_at
        return self.born + self.fall_time + self.rest_time

    def pose(self, now):
        progress = min(1, (now - self.born) / self.fall_time)
        flutter = sin(progress * self.rhythm + self.phase)
        x = self.landing_x + self.breeze * (1 - progress)
        left, right = self.x_bounds
        sway = min(self.sway, x - left, right - x)
        x += sway * sin(pi * progress) * flutter
        # Keep a steady fall and ease into the landing over the last few moments.
        fall = progress + progress**8 * (1 - progress)
        y = -24 + (self.landing_y + 24) * fall
        angle = self.landing_angle + flutter * self.tilt * (1 - progress)
        fade_time = self.born + self.fall_time + self.rest_time - 800
        opacity = max(0, 255 - round(255 * max(0, now - fade_time) / 800))
        return (round(x), round(y)), angle, opacity


class FallingLeaves:
    def __init__(self, size, foreground, *, landing_line, stall, random=None):
        self.width, self.height = size
        self.foreground = foreground
        self.foreground_top = foreground.get_bounding_rects()[0].top
        self.landing_line = landing_line
        self.random = Random() if random is None else random
        self.sprites = []
        for color in ("red", "orange"):
            image = pygame.image.load(PROJECT_ROOT / "assets" / f"cafe-leaf-{color}.png").convert_alpha()
            bounds = image.get_bounding_rect(min_alpha=24)
            target = bounds.fit(pygame.Rect(0, 0, 64, 64))
            self.sprites.append(pygame.transform.smoothscale(image.subsurface(bounds), target.size))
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
            self.colors = [0, 1]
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
            sprite = self.rotated_sprite(leaf, leaf.landing_angle)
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

    def rotated_sprite(self, leaf, angle):
        return pygame.transform.rotozoom(self.sprites[leaf.sprite], angle, leaf.size / 64)

    def touches_foreground(self, leaf, now):
        position, angle, _ = leaf.pose(now)
        if position[1] + leaf.size < self.foreground_top:
            return False
        sprite = self.rotated_sprite(leaf, angle)
        rect = sprite.get_rect(center=position)
        return self.foreground.overlap(pygame.mask.from_surface(sprite), rect.topleft) is not None

    def draw(self, scene):
        for leaf in self.leaves:
            position, angle, opacity = leaf.pose(self.now)
            sprite = self.rotated_sprite(leaf, angle)
            if opacity < 255:
                sprite.set_alpha(opacity)
            scene.blit(sprite, sprite.get_rect(center=position))
