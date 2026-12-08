from random import Random
import unittest
from unittest.mock import patch

import pygame

from game.app import fit_background
from game.cafe_preview import foreground_mask
from game.config import PROJECT_ROOT
from game.falling_leaves import RED_LEAF, FallingLeaves


class FallingLeavesTests(unittest.TestCase):
    def setUp(self):
        driver = patch.dict("os.environ", {"SDL_VIDEODRIVER": "dummy"})
        driver.start()
        self.addCleanup(driver.stop)
        pygame.display.init()
        self.addCleanup(pygame.display.quit)
        pygame.display.set_mode((32, 32))
        self.size = (543, 649)
        self.landing_line = 580
        self.stall = pygame.Rect(130, 287, 282, 293)
        backdrop = pygame.image.load(PROJECT_ROOT / "assets" / "cafe-scene-background.png")
        self.foreground = foreground_mask(fit_background(backdrop, self.size))

    def test_spawn_sequence_and_motion_are_independent_of_frame_rate(self):
        final_states = []
        for fps in (30, 60, 120):
            animation = FallingLeaves(self.size, self.foreground, landing_line=self.landing_line,
                                      stall=self.stall, random=Random(42))
            animation.start(250)
            for frame in range(18 * fps + 1):
                animation.update(250 + round(1000 * frame / fps))
                self.assertEqual(len(animation.leaves), len({leaf.lane for leaf in animation.leaves}))
            final_states.append([(leaf, leaf.pose(animation.now)) for leaf in animation.leaves])
        self.assertTrue(final_states[0])
        self.assertEqual(final_states[0], final_states[1])
        self.assertEqual(final_states[1], final_states[2])

    def test_red_leaves_disappear_at_the_curve_and_orange_leaves_settle(self):
        animation = FallingLeaves(self.size, self.foreground, landing_line=self.landing_line,
                                  stall=self.stall, random=Random(27))
        animation.start(0)
        animation.update(2300)
        self.assertEqual({leaf.sprite for leaf in animation.leaves}, {0, 1})
        red = next(leaf for leaf in animation.leaves if leaf.sprite == RED_LEAF)
        leaf = next(leaf for leaf in animation.leaves if leaf.sprite != RED_LEAF)
        contact = red.disappear_at
        self.assertLess(contact, red.born + red.fall_time)
        self.assertFalse(animation.touches_foreground(red, contact - 1))
        self.assertTrue(animation.touches_foreground(red, contact))
        animation.update(contact - 1)
        self.assertIn(red, animation.leaves)
        animation.update(contact)
        self.assertNotIn(red, animation.leaves)
        self.assertIn(leaf, animation.leaves)
        landing = leaf.born + leaf.fall_time
        settled = leaf.pose(landing)
        self.assertEqual(settled[0], (round(leaf.landing_x), round(leaf.landing_y)))
        sprite = animation.rotated_sprite(leaf, settled[1])
        pixels = sprite.get_bounding_rect(min_alpha=24).move(sprite.get_rect(center=settled[0]).topleft)
        self.assertEqual(pixels.bottom, self.landing_line)
        self.assertEqual(settled[2], 255)
        faded = leaf.pose(landing + leaf.rest_time - 400)
        self.assertEqual(faded[:2], settled[:2])
        self.assertIn(faded[2], range(125, 131))
        animation.update(landing + leaf.rest_time)
        self.assertNotIn(leaf, animation.leaves)
        animation.start(20_000)
        animation.update(20_199)
        self.assertEqual(animation.leaves, [])

    def test_red_leaves_drift_on_both_sides_without_crossing_the_stall(self):
        animation = FallingLeaves(self.size, self.foreground, landing_line=self.landing_line,
                                  stall=self.stall, random=Random(42))
        animation.start(0)
        sides = set()
        for now in range(0, 25_000, 25):
            animation.update(now)
            for leaf in animation.leaves:
                if leaf.sprite != RED_LEAF:
                    continue
                position, angle, _ = leaf.pose(now)
                sprite = animation.rotated_sprite(leaf, angle)
                rect = sprite.get_bounding_rect().move(sprite.get_rect(center=position).topleft)
                if rect.right <= self.stall.left:
                    sides.add("left")
                else:
                    self.assertGreaterEqual(rect.left, self.stall.right)
                    sides.add("right")
        self.assertEqual(sides, {"left", "right"})
