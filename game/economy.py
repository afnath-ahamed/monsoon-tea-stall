"""Session economy for automatic sales and café upgrades."""

from dataclasses import dataclass
from random import Random


SALE_INTERVAL = 2000
EARNING_POP_TIME = 1050
TIP_VALUE = 20
TIP_CHANCE = 0.25
TIP_FLIGHT = 550
TIP_BOUNCE = 210


@dataclass(frozen=True)
class Upgrade:
    name: str
    cost: int
    profit_bonus: int = 0
    tip_bonus: float = 0
    quantity_limit: int = 1
    prerequisite: "Upgrade | None" = None
    tip_value_bonus: int = 0


COUNTER_REPAIR = Upgrade("Counter Repair", 150, 20)
PAPER_LANTERN = Upgrade("Paper Lantern", 1200, tip_bonus=0.02)
MAPLEWOOD_SIGN = Upgrade("Maplewood Sign", 500, profit_bonus=50)
GARDEN_STOOL = Upgrade("Garden Stool", 750, profit_bonus=25, quantity_limit=4)
MOKA_POT = Upgrade("Moka Pot", 7000, profit_bonus=200, tip_value_bonus=20)
CERAMIC_CUP = Upgrade(
    "Ceramic Cup", 300, profit_bonus=30, quantity_limit=5,
    prerequisite=COUNTER_REPAIR, tip_value_bonus=5,
)
AVAILABLE_UPGRADES = {
    0: COUNTER_REPAIR,
    1: MAPLEWOOD_SIGN,
    2: PAPER_LANTERN,
    3: GARDEN_STOOL,
    4: MOKA_POT,
    5: CERAMIC_CUP,
}


class CafeEconomy:
    def __init__(self, now=0, *, random=None):
        self.balance = 80
        self.earned_per_sale = 10
        self.tip_chance = TIP_CHANCE
        self.tip_value = TIP_VALUE
        self.purchased = {}
        self.next_sale = now + SALE_INTERVAL
        self.last_sale = None
        self.random = Random() if random is None else random
        self.tip_started = None
        self.pending_tip_value = None
        self.last_tip = None

    def advance(self, now):
        if now < self.next_sale:
            return False
        first_sale = self.next_sale
        sales = (now - first_sale) // SALE_INTERVAL + 1
        self.balance += sales * self.earned_per_sale
        self.next_sale += sales * SALE_INTERVAL
        self.last_sale = (self.next_sale - SALE_INTERVAL, self.earned_per_sale)
        if self.tip_started is None:
            for sale_at in range(first_sale, self.next_sale, SALE_INTERVAL):
                if self.random.random() < self.tip_chance:
                    self.tip_started = sale_at
                    self.pending_tip_value = self.tip_value
                    break
        return True

    def collect_tip(self, now):
        if self.tip_started is None or now < self.tip_started:
            return False
        self.tip_started = None
        self.balance += self.pending_tip_value
        self.last_tip = (now, self.pending_tip_value)
        self.pending_tip_value = None
        return True

    def is_unlocked(self, upgrade):
        return upgrade.prerequisite is None or upgrade.prerequisite in self.purchased

    def visible_upgrades(self):
        return sorted(
            ((index, upgrade) for index, upgrade in AVAILABLE_UPGRADES.items() if self.is_unlocked(upgrade)),
            key=lambda entry: entry[1].cost,
        )

    def can_buy(self, upgrade):
        return (
            self.is_unlocked(upgrade)
            and self.purchased.get(upgrade, 0) < upgrade.quantity_limit
            and self.balance >= upgrade.cost
        )

    def buy(self, upgrade, now):
        self.advance(now)
        if not self.can_buy(upgrade):
            return False
        self.balance -= upgrade.cost
        self.purchased[upgrade] = self.purchased.get(upgrade, 0) + 1
        self.earned_per_sale += upgrade.profit_bonus
        self.tip_chance += upgrade.tip_bonus
        self.tip_value += upgrade.tip_value_bonus
        return True
