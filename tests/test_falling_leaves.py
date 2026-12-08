from random import Random
import unittest
from unittest.mock import patch

import pygame

from game.falling_leaves import FallingLeaves


class FallingLeavesTests(unittest.TestCase):
    def setUp(self):
        driver = patch.dict("os.environ", {"SDL_VIDEODRIVER": "dummy"})
        driver.start()
        self.addCleanup(driver.stop)
        pygame.display.init()
        self.addCleanup(pygame.display.quit)
        pygame.display.set_mode((32, 32))

    def test_spawn_sequence_and_motion_are_independent_of_frame_rate(self):
        final_states = []
        for fps in (30, 60, 120):
            animation = FallingLeaves((543, 649), Random(42))
            animation.start(250)
            for frame in range(18 * fps + 1):
                animation.update(250 + round(1000 * frame / fps))
                self.assertEqual(len(animation.leaves), len({leaf.lane for leaf in animation.leaves}))
            final_states.append([(leaf, leaf.pose(animation.now, animation.width)) for leaf in animation.leaves])
        self.assertTrue(final_states[0])
        self.assertEqual(final_states[0], final_states[1])
        self.assertEqual(final_states[1], final_states[2])

    def test_leaves_use_both_sprites_and_settle_before_fading(self):
        animation = FallingLeaves((543, 649), Random(27))
        animation.start(0)
        animation.update(2300)
        self.assertEqual({leaf.sprite for leaf in animation.leaves}, {0, 1})
        leaf = animation.leaves[0]
        landing = leaf.born + leaf.fall_time
        settled = leaf.pose(landing, animation.width)
        self.assertEqual(settled[0], (round(leaf.landing_x), round(leaf.landing_y)))
        self.assertEqual(settled[2], 255)
        faded = leaf.pose(landing + leaf.rest_time - 400, animation.width)
        self.assertEqual(faded[:2], settled[:2])
        self.assertIn(faded[2], range(125, 131))
        animation.update(landing + leaf.rest_time)
        self.assertNotIn(leaf, animation.leaves)
        animation.start(20_000)
        animation.update(20_199)
        self.assertEqual(animation.leaves, [])
