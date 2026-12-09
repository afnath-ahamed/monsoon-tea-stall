import unittest

from game.economy import COUNTER_REPAIR, CafeEconomy


class CafeEconomyTests(unittest.TestCase):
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
