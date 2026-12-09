"""Read and write the versioned, single-slot café save."""

from dataclasses import dataclass
import json

from .economy import (
    CERAMIC_CUP, COUNTER_REPAIR, GARDEN_STOOL, MAPLEWOOD_SIGN, MOKA_POT, PAPER_LANTERN,
    SALE_INTERVAL, TIP_BOUNCE, TIP_FLIGHT, TIP_VALUE, CafeEconomy, Upgrade,
)
from .preferences import write_json


SAVE_VERSION = 2
UPGRADE_IDS = {
    "ceramic_cup": CERAMIC_CUP,
    "counter_repair": COUNTER_REPAIR,
    "garden_stool": GARDEN_STOOL,
    "maplewood_sign": MAPLEWOOD_SIGN,
    "moka_pot": MOKA_POT,
    "paper_lantern": PAPER_LANTERN,
}


@dataclass(frozen=True)
class Progress:
    balance: int
    purchases: dict[Upgrade, int]
    until_sale: int
    pending_tip: int | None

    @classmethod
    def capture(cls, economy, now):
        return cls(economy.balance, dict(economy.purchased),
                   max(0, economy.next_sale - now), economy.pending_tip_value)

    def resume(self, now):
        economy = CafeEconomy(now)
        economy.balance = self.balance
        economy.next_sale = now + self.until_sale
        for upgrade, count in self.purchases.items():
            economy.purchased[upgrade] = count
            economy.earned_per_sale += count * upgrade.profit_bonus
            economy.tip_chance += count * upgrade.tip_bonus
            economy.tip_value += count * upgrade.tip_value_bonus
        if self.pending_tip is not None:
            economy.tip_started = now - TIP_FLIGHT - TIP_BOUNCE
            economy.pending_tip_value = self.pending_tip
        return economy

    def save(self, path):
        write_json(path, {
            "version": SAVE_VERSION,
            "balance": self.balance,
            "purchases": {key: self.purchases[upgrade] for key, upgrade in UPGRADE_IDS.items()
                          if upgrade in self.purchases},
            "until_sale": self.until_sale,
            "pending_tip": self.pending_tip,
        })


def load_progress(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    if not isinstance(data, dict) or type(data.get("version")) is not int or data["version"] not in (1, SAVE_VERSION):
        raise ValueError("Unsupported café save version")
    balance = data.get("balance")
    purchases = data.get("purchases")
    until_sale = data.get("until_sale")
    pending_tip = data.get("pending_tip")
    if data["version"] == 1:
        if type(pending_tip) is not bool:
            raise ValueError("Invalid café save fields")
        pending_tip = TIP_VALUE if pending_tip else None
    if (type(balance) is not int or balance < 0 or not isinstance(purchases, dict)
            or type(until_sale) is not int or not 0 <= until_sale <= SALE_INTERVAL
            or (pending_tip is not None and (type(pending_tip) is not int or pending_tip < TIP_VALUE))):
        raise ValueError("Invalid café save fields")
    owned = {}
    for key, count in purchases.items():
        upgrade = UPGRADE_IDS.get(key)
        if upgrade is None or type(count) is not int or not 1 <= count <= upgrade.quantity_limit:
            raise ValueError("Invalid café upgrade quantity")
        owned[upgrade] = count
    if any(upgrade.prerequisite is not None and upgrade.prerequisite not in owned for upgrade in owned):
        raise ValueError("Missing café upgrade prerequisite")
    max_tip = TIP_VALUE + sum(upgrade.tip_value_bonus * count for upgrade, count in owned.items())
    if pending_tip is not None and pending_tip > max_tip:
        raise ValueError("Invalid café tip value")
    return Progress(balance, owned, until_sale, pending_tip)
