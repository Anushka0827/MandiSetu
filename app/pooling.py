"""Collective selling: how pooling produce into full truck loads changes what each member keeps."""

from __future__ import annotations

from typing import Any

from . import markets
from .catalog import COMMODITIES
from .costs import VEHICLES, net_per_quintal, transport_plan
from .models import PoolRequest
from .service import UnknownInput, build_assumptions

# Indicative grade differential vs the reported (FAQ) price. ASSUMPTION - buyer decides.
GRADE_FACTOR = {"A": 1.0, "B": 0.95, "C": 0.88}


def simulate(req: PoolRequest, modal_price: float) -> dict[str, Any]:
    commodity = COMMODITIES.get(req.commodity)
    market = markets.get_location(req.market_id)
    origin = markets.get_location(req.origin_id)
    if commodity is None or market is None or origin is None:
        raise UnknownInput("unknown commodity, market or origin")
    assumptions = build_assumptions(req.assumptions)
    dist = markets.road_distance_km(origin, market)
    total_qty = sum(m.quantity_qtl for m in req.members)
    pooled = transport_plan(total_qty, dist, assumptions.transport_rate_multiplier)

    members_out = []
    for member in req.members:
        price = modal_price * GRADE_FACTOR[member.grade]
        solo_plan = transport_plan(member.quantity_qtl, dist, assumptions.transport_rate_multiplier)
        solo = net_per_quintal(price, commodity, dist, solo_plan["per_qtl"], assumptions)
        pool = net_per_quintal(price, commodity, dist, pooled["per_qtl"], assumptions)
        members_out.append(
            {
                "name": member.name,
                "quantity_qtl": member.quantity_qtl,
                "grade": member.grade,
                "solo_vehicle": solo_plan["vehicle"],
                "solo_transport_per_qtl": solo_plan["per_qtl"],
                "pooled_transport_per_qtl": pooled["per_qtl"],
                "solo_net_per_qtl": solo["net"],
                "pooled_net_per_qtl": pool["net"],
                "extra_total_if_pooled": round((pool["net"] - solo["net"]) * member.quantity_qtl, 2),
            }
        )

    truck_cap = VEHICLES["truck"]["capacity_qtl"]
    to_fill = max(0.0, truck_cap - (total_qty % truck_cap)) if total_qty % truck_cap else 0.0
    return {
        "commodity": req.commodity,
        "market": market["name"],
        "origin": origin["name"],
        "distance_km": dist,
        "total_quantity_qtl": round(total_qty, 1),
        "reported_modal_price": modal_price,
        "pooled_transport": pooled,
        "members": members_out,
        "pool_extra_total": round(sum(m["extra_total_if_pooled"] for m in members_out), 2),
        "quintals_needed_to_fill_next_truck": round(to_fill, 1),
        "notes": [
            "Transport cost is shared in proportion to quantity.",
            "Grade differentials (A 100%, B 95%, C 88%) are indicative assumptions; the buyer decides grading.",
            "Estimates only. Pooling needs a written agreement on grading, weighing and payment split.",
        ],
    }
