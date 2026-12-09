"""Net realization: what a farmer actually keeps per quintal, not the headline price.

All rates are assumptions (see catalog.py) and are returned to the UI so the farmer can
see and question them. Nothing here predicts future prices.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import Any

from .catalog import Commodity

# capacity in quintals (1 quintal = 100 kg); rate is an all-in Rs/km assumption.
VEHICLES: dict[str, dict[str, float]] = {
    "pickup": {"capacity_qtl": 20, "rate_per_km": 14.0},
    "mini_truck": {"capacity_qtl": 40, "rate_per_km": 18.0},
    "truck": {"capacity_qtl": 100, "rate_per_km": 28.0},
}
MIN_BILLED_KM = 15.0


@dataclass(frozen=True)
class Assumptions:
    hamali_per_qtl: float = 12.0  # loading + unloading labour
    interest_annual_pct: float = 12.0  # cost of waiting for money
    payment_delay_days: float = 1.0
    speed_kmph: float = 35.0
    commission_pct: float | None = None  # None -> use crop default
    market_fee_pct: float | None = None
    transport_rate_multiplier: float = 1.0

    def with_overrides(self, **overrides: Any) -> Assumptions:
        clean = {k: v for k, v in overrides.items() if v is not None}
        return replace(self, **clean)


def transport_plan(
    quantity_qtl: float, distance_km: float, rate_multiplier: float = 1.0
) -> dict[str, Any]:
    """Cheapest vehicle choice for the lot. Under-filled vehicles cost more per quintal."""
    billed_km = max(distance_km, MIN_BILLED_KM)
    best: dict[str, Any] | None = None
    for name, spec in VEHICLES.items():
        trips = math.ceil(quantity_qtl / spec["capacity_qtl"])
        total = trips * billed_km * spec["rate_per_km"] * rate_multiplier
        plan = {
            "vehicle": name,
            "trips": trips,
            "total_cost": round(total, 2),
            "per_qtl": round(total / quantity_qtl, 2),
            "fill_pct": round(
                min(100.0, quantity_qtl / (trips * spec["capacity_qtl"]) * 100), 1
            ),
        }
        if best is None or (plan["total_cost"], plan["trips"]) < (
            best["total_cost"],
            best["trips"],
        ):
            best = plan
    assert best is not None
    return best


def transit_hours(distance_km: float, speed_kmph: float) -> float:
    return round(distance_km / max(speed_kmph, 1.0) + 2.0, 1)  # +2h loading/unloading


def net_per_quintal(
    price: float,
    commodity: Commodity,
    distance_km: float,
    transport_per_qtl: float,
    assumptions: Assumptions,
) -> dict[str, float]:
    commission_pct = (
        assumptions.commission_pct
        if assumptions.commission_pct is not None
        else commodity["commission_pct"]
    )
    fee_pct = (
        assumptions.market_fee_pct
        if assumptions.market_fee_pct is not None
        else commodity["market_fee_pct"]
    )
    hours = transit_hours(distance_km, assumptions.speed_kmph)
    breakdown = {
        "commission": price * commission_pct / 100,
        "market_fee": price * fee_pct / 100,
        "hamali": assumptions.hamali_per_qtl,
        "transport": transport_per_qtl,
        "shrinkage": price * commodity["shrink_pct_per_24h"] / 100 * hours / 24,
        "payment_delay": price
        * assumptions.interest_annual_pct
        / 100
        * assumptions.payment_delay_days
        / 365,
    }
    breakdown = {k: round(v, 2) for k, v in breakdown.items()}
    net = round(price - sum(breakdown.values()), 2)
    return {"gross": round(price, 2), **breakdown, "net": net}
