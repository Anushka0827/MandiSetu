"""Core comparison: price + distance + costs -> ranked net realization per market."""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any

from . import markets
from .catalog import COMMODITIES
from .costs import Assumptions, net_per_quintal, transport_plan
from .data_sources import PriceStore
from .models import AssumptionOverrides, CompareRequest

DISCLAIMER = (
    "Net amounts are ESTIMATES built from reported prices and editable cost assumptions. "
    "They are not guaranteed outcomes. Confirm the price with the buyer before you load."
)


class UnknownInput(ValueError):
    pass


def build_assumptions(overrides: AssumptionOverrides | None) -> Assumptions:
    if overrides is None:
        return Assumptions()
    return Assumptions().with_overrides(
        commission_pct=overrides.commission_pct,
        market_fee_pct=overrides.market_fee_pct,
        payment_delay_days=overrides.payment_delay_days,
        hamali_per_qtl=overrides.hamali_per_qtl,
        transport_rate_multiplier=overrides.transport_rate_multiplier,
    )


def confidence(mode: str, age_days: int, spread_pct: float) -> str:
    """How much to trust the displayed price (not a forecast)."""
    if mode != "live":
        return "demo"
    if age_days <= 1 and spread_pct <= 25:
        return "high"
    if age_days <= 3 and spread_pct <= 40:
        return "medium"
    return "low"


def _build_market_option(
    rec: Any,
    market: dict[str, Any],
    commodity: dict[str, Any],
    origin: dict[str, Any],
    quantity_qtl: float,
    assumptions: Assumptions,
    mode: str,
    today: date,
) -> dict[str, Any]:
    """Compute transport, net realization scenarios, and metadata for one market."""
    dist = markets.road_distance_km(origin, market)
    plan = transport_plan(quantity_qtl, dist, assumptions.transport_rate_multiplier)
    scenarios = {
        label: net_per_quintal(price, commodity, dist, plan["per_qtl"], assumptions)
        for label, price in (("low", rec.min_price), ("base", rec.modal_price), ("high", rec.max_price))
    }
    age = max((today - rec.arrival_date).days, 0)
    spread = round((rec.max_price - rec.min_price) / rec.modal_price * 100, 1)
    base = scenarios["base"]
    return {
        "market_id": market["id"],
        "market": market["name"],
        "state": market["state"],
        "distance_km": dist,
        "transport": plan,
        "price": {
            "min": rec.min_price,
            "modal": rec.modal_price,
            "max": rec.max_price,
            "unit": rec.unit,
            "grade": rec.grade or "n/a",
            "variety": rec.variety or "n/a",
            "arrival_date": rec.arrival_date.isoformat(),
            "source": rec.source,
            "verified": rec.verified,
        },
        "age_days": age,
        "spread_pct": spread,
        "confidence": confidence(mode, age, spread),
        "net_per_qtl": {k: v["net"] for k, v in scenarios.items()},
        "net_total_base": round(base["net"] * quantity_qtl, 2),
        "breakdown": {k: v for k, v in base.items() if k not in ("net",)},
    }


def _rank_options(options: list[dict[str, Any]]) -> None:
    """Sort options by base net realization and annotate net vs. headline ranks."""
    options.sort(key=lambda o: o["net_per_qtl"]["base"], reverse=True)
    if not options:
        return
    best = options[0]["net_per_qtl"]["base"]
    for rank, opt in enumerate(options, start=1):
        opt["rank"] = rank
        opt["net_gap_vs_best"] = round(best - opt["net_per_qtl"]["base"], 2)
        opt["headline_rank"] = 0
    # Headline-price rank shows farmers why "highest price" can mislead
    for rank, opt in enumerate(sorted(options, key=lambda o: o["price"]["modal"], reverse=True), start=1):
        opt["headline_rank"] = rank


async def compare(store: PriceStore, req: CompareRequest, today: date | None = None) -> dict[str, Any]:
    commodity = COMMODITIES.get(req.commodity)
    origin = markets.get_location(req.origin_id)
    if commodity is None or origin is None:
        raise UnknownInput("unknown commodity or origin")
    today = today or datetime.now(UTC).date()
    assumptions = build_assumptions(req.assumptions)
    records, mode = await store.get_prices(req.commodity)

    options: list[dict[str, Any]] = []
    skipped = 0
    for rec in records:
        market = markets.find_market(rec.market)
        if market is None:
            skipped += 1
            continue
        options.append(_build_market_option(rec, market, commodity, origin, req.quantity_qtl, assumptions, mode, today))

    _rank_options(options)

    return {
        "commodity": req.commodity,
        "commodity_name": commodity["name"],
        "quantity_qtl": req.quantity_qtl,
        "origin": {"id": origin["id"], "name": origin["name"], "state": origin["state"]},
        "mode": mode,
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "options": options,
        "skipped_markets_without_location": skipped,
        "assumptions": {
            "commission_pct": assumptions.commission_pct if assumptions.commission_pct is not None else commodity["commission_pct"],
            "market_fee_pct": assumptions.market_fee_pct if assumptions.market_fee_pct is not None else commodity["market_fee_pct"],
            "hamali_per_qtl": assumptions.hamali_per_qtl,
            "payment_delay_days": assumptions.payment_delay_days,
            "interest_annual_pct": assumptions.interest_annual_pct,
            "shrink_pct_per_24h": commodity["shrink_pct_per_24h"],
            "road_factor": markets.ROAD_FACTOR,
            "transport_rate_multiplier": assumptions.transport_rate_multiplier,
        },
        "disclaimer": DISCLAIMER,
    }
