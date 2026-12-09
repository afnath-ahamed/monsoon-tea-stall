"""Session economy for automatic sales and café upgrades."""

from dataclasses import dataclass


SALE_INTERVAL = 2000
EARNING_POP_TIME = 1050


@dataclass(frozen=True)
class Upgrade:
    name: str
    cost: int
    profit_bonus: int


COUNTER_REPAIR = Upgrade("Counter Repair", 150, 20)


class CafeEconomy:
    def __init__(self, now=0):
        self.balance = 80
        self.earned_per_sale = 10
        self.purchased = set()
        self.next_sale = now + SALE_INTERVAL
        self.last_sale = None

    def advance(self, now):
        if now < self.next_sale:
            return False
        sales = (now - self.next_sale) // SALE_INTERVAL + 1
        self.balance += sales * self.earned_per_sale
        self.next_sale += sales * SALE_INTERVAL
        self.last_sale = (self.next_sale - SALE_INTERVAL, self.earned_per_sale)
        return True

    def can_buy(self, upgrade):
        return upgrade not in self.purchased and self.balance >= upgrade.cost

    def buy(self, upgrade, now):
        self.advance(now)
        if not self.can_buy(upgrade):
            return False
        self.balance -= upgrade.cost
        self.purchased.add(upgrade)
        self.earned_per_sale += upgrade.profit_bonus
        return True
