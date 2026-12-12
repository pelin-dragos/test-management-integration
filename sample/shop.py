"""A tiny shop, only here to produce real test reports.

`SAMPLE_BREAK` switches failures on, comma separated: `total`, `coupon`, `shipping`, `flaky`.
"""

import os
from pathlib import Path


def broken(name: str) -> bool:
    return name in os.environ.get("SAMPLE_BREAK", "").split(",")


def total(prices: list[int]) -> int:
    return sum(prices[1:] if broken("total") else prices)


def apply_coupon(amount: int, percent: int) -> int:
    if not 0 <= percent <= 100:
        raise ValueError("percent must be between 0 and 100")
    return amount if broken("coupon") else amount - amount * percent // 100


def shipping_cost(amount: int) -> int:
    free = amount > 100 if broken("shipping") else amount >= 100
    return 0 if free else 10


def stock_answers(marker: Path) -> bool:
    """With `flaky` on, fails the first time and works the second."""
    if not broken("flaky") or marker.exists():
        return True
    marker.touch()
    return False
