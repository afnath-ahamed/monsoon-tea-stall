import unittest
from random import Random

from game.economy import CERAMIC_CUP, COUNTER_REPAIR, GARDEN_STOOL, MAPLEWOOD_SIGN, MOKA_POT, PAPER_LANTERN, CafeEconomy


class CafeEconomyTests(unittest.TestCase):
    def test_batched_sales_match_individual_tip_rolls(self):
        batched = CafeEconomy(random=Random(7))
        individual = CafeEconomy(random=Random(7))
        batched.advance(10_000)
        for now in range(2000, 10_001, 2000):
            individual.advance(now)
        self.assertEqual(batched.balance, 130)
        self.assertEqual(batched.last_sale, individual.last_sale)
        self.assertEqual(batched.next_sale, individual.next_sale)
        self.assertEqual(batched.tip_started, individual.tip_started)
        self.assertEqual(batched.tip_started, 4000)
        self.assertEqual(batched.pending_tip_value, 20)
        self.assertEqual(batched.random.getstate(), individual.random.getstate())
        self.assertTrue(batched.collect_tip(10_000))
        self.assertFalse(batched.collect_tip(10_000))
        self.assertEqual(batched.balance, 150)

    def test_tip_value_upgrades_stack_and_only_affect_new_coins(self):
        economy = CafeEconomy(random=Random(1))
        economy.advance(2000)
        economy.balance = 8000
        self.assertTrue(economy.buy(COUNTER_REPAIR, 2000))
        self.assertTrue(economy.buy(CERAMIC_CUP, 2000))
        self.assertTrue(economy.buy(MOKA_POT, 2000))
        self.assertEqual(economy.tip_value, 45)
        self.assertEqual(economy.pending_tip_value, 20)
        self.assertTrue(economy.collect_tip(2000))
        self.assertEqual(economy.last_tip, (2000, 20))
        self.assertFalse(economy.collect_tip(2000))
        economy.random = Random(1)
        economy.advance(4000)
        self.assertTrue(economy.collect_tip(4000))
        self.assertEqual(economy.last_tip, (4000, 45))

    def test_five_ceramic_cups_require_the_shelf_and_add_profit_individually(self):
        economy = CafeEconomy()
        economy.balance = 1950
        self.assertFalse(economy.buy(CERAMIC_CUP, 0))
        self.assertEqual(economy.balance, 1950)
        self.assertTrue(economy.buy(COUNTER_REPAIR, 0))
        for count in range(1, 6):
            self.assertTrue(economy.buy(CERAMIC_CUP, 0))
            self.assertEqual(economy.purchased[CERAMIC_CUP], count)
            self.assertEqual(economy.earned_per_sale, 30 + 30 * count)
        self.assertFalse(economy.buy(CERAMIC_CUP, 0))
        self.assertEqual(economy.balance, 300)
        economy.advance(2000)
        self.assertEqual(economy.last_sale, (2000, 180))

    def test_moka_pot_costs_yen_once_and_applies_to_future_sales(self):
        economy = CafeEconomy()
        economy.balance = 10_640
        for upgrade in (COUNTER_REPAIR, MAPLEWOOD_SIGN, *(GARDEN_STOOL,) * 4):
            self.assertTrue(economy.buy(upgrade, 0))
        self.assertFalse(economy.buy(MOKA_POT, 1999))
        self.assertTrue(economy.buy(MOKA_POT, 2000))
        self.assertEqual(economy.last_sale, (2000, 180))
        self.assertEqual(economy.balance, 170)
        economy.balance = 7000
        self.assertFalse(economy.buy(MOKA_POT, 2000))
        economy.advance(4000)
        self.assertEqual(economy.last_sale, (4000, 380))
        self.assertEqual(economy.balance, 7380)

    def test_garden_stools_are_bought_individually_and_stack_with_profit_upgrades(self):
        economy = CafeEconomy()
        economy.balance = 1399
        self.assertTrue(economy.buy(COUNTER_REPAIR, 0))
        self.assertTrue(economy.buy(MAPLEWOOD_SIGN, 0))
        self.assertFalse(economy.buy(GARDEN_STOOL, 1999))
        self.assertTrue(economy.buy(GARDEN_STOOL, 2000))
        self.assertEqual(economy.purchased[GARDEN_STOOL], 1)
        self.assertEqual(economy.last_sale, (2000, 80))
        self.assertEqual(economy.balance, 79)
        economy.advance(4000)
        self.assertEqual(economy.last_sale, (4000, 105))
        economy.balance = 3000
        for count in range(2, 5):
            self.assertTrue(economy.buy(GARDEN_STOOL, 4000))
            self.assertEqual(economy.purchased[GARDEN_STOOL], count)
        self.assertEqual(economy.balance, 750)
        self.assertFalse(economy.buy(GARDEN_STOOL, 4000))
        economy.advance(6000)
        self.assertEqual(economy.last_sale, (6000, 180))
        self.assertEqual(economy.balance, 930)

    def test_maplewood_sign_costs_yen_once_and_stacks_with_repair(self):
        economy = CafeEconomy()
        economy.balance = 649
        self.assertTrue(economy.buy(COUNTER_REPAIR, 0))
        self.assertFalse(economy.buy(MAPLEWOOD_SIGN, 1999))
        self.assertTrue(economy.buy(MAPLEWOOD_SIGN, 2000))
        self.assertEqual(economy.last_sale, (2000, 30))
        self.assertEqual(economy.balance, 29)
        self.assertFalse(economy.buy(MAPLEWOOD_SIGN, 2000))
        economy.advance(4000)
        self.assertEqual(economy.last_sale, (4000, 80))
        self.assertEqual(economy.balance, 109)

    def test_lantern_increases_tip_chance_once_without_changing_tip_value(self):
        class BoundaryRoll:
            def random(self):
                return 0.26

        economy = CafeEconomy(random=BoundaryRoll())
        economy.advance(2000)
        self.assertIsNone(economy.tip_started)
        self.assertFalse(economy.buy(PAPER_LANTERN, 2000))
        economy.balance = 1200
        self.assertTrue(economy.buy(PAPER_LANTERN, 2000))
        self.assertEqual(economy.balance, 0)
        self.assertAlmostEqual(economy.tip_chance, 0.27)
        self.assertFalse(economy.buy(PAPER_LANTERN, 2000))
        economy.advance(4000)
        self.assertTrue(economy.collect_tip(4000))
        self.assertEqual(economy.balance, 30)

    def test_repair_costs_yen_once_and_only_affects_later_sales(self):
        economy = CafeEconomy(100)
        self.assertFalse(economy.buy(COUNTER_REPAIR, 14_099))
        self.assertEqual(economy.balance, 140)
        self.assertTrue(economy.buy(COUNTER_REPAIR, 14_100))
        self.assertEqual(economy.balance, 0)
        self.assertEqual(economy.last_sale, (14_100, 10))
        economy.advance(16_100)
        self.assertEqual(economy.balance, 30)
        economy.advance(26_100)
        self.assertFalse(economy.buy(COUNTER_REPAIR, 26_100))
        self.assertEqual(economy.balance, 180)

    def test_tip_waits_for_collection_and_pays_only_once(self):
        economy = CafeEconomy(random=Random(1))
        self.assertFalse(economy.collect_tip(1999))
        economy.advance(2000)
        self.assertEqual(economy.tip_started, 2000)
        economy.advance(4000)
        self.assertEqual(economy.tip_started, 2000)
        self.assertTrue(economy.collect_tip(4100))
        self.assertEqual(economy.balance, 120)
        self.assertEqual(economy.last_tip, (4100, 20))
        self.assertFalse(economy.collect_tip(4101))
        self.assertEqual(economy.balance, 120)
