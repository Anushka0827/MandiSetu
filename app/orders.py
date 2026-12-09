"""Order and transaction tracking: an explicit state machine with an audit trail."""

from __future__ import annotations

import itertools
import json
import re
from datetime import UTC, datetime
from typing import Any

from .config import DATA_DIR

ALLOWED: dict[str, set[str]] = {
    "LISTED": {"OFFER_RECEIVED", "CANCELLED"},
    "OFFER_RECEIVED": {"ACCEPTED", "REJECTED", "CANCELLED"},
    "ACCEPTED": {"DISPATCHED", "CANCELLED"},
    "DISPATCHED": {"DELIVERED"},
    "DELIVERED": {"PAYMENT_RECEIVED"},
    "PAYMENT_RECEIVED": set(),
    "REJECTED": {"LISTED"},  # farmer may relist
    "CANCELLED": set(),
}
# who is allowed to trigger each target state
ACTOR_FOR: dict[str, set[str]] = {
    "OFFER_RECEIVED": {"buyer", "system"},
    "ACCEPTED": {"farmer", "fpo"},
    "REJECTED": {"farmer", "fpo"},
    "CANCELLED": {"farmer", "fpo", "buyer"},
    "DISPATCHED": {"farmer", "fpo"},
    "DELIVERED": {"buyer"},
    "PAYMENT_RECEIVED": {"farmer", "fpo"},
    "LISTED": {"farmer", "fpo"},
}


class OrderError(ValueError):
    pass


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def gstin_format_ok(gstin: str) -> bool:
    """Format check only. A real check must query the GST portal."""
    return bool(re.fullmatch(r"\d{2}[A-Z]{5}\d{4}[A-Z][A-Z\d]Z[A-Z\d]", gstin or ""))


def load_buyers() -> list[dict[str, Any]]:
    with (DATA_DIR / "buyers.json").open(encoding="utf-8") as fh:
        return json.load(fh)["buyers"]


def buyer_view(buyer: dict[str, Any]) -> dict[str, Any]:
    checks = [
        {"label": "GSTIN format valid", "ok": gstin_format_ok(buyer["gstin"]), "real_check": False},
        {"label": "APMC licence on file", "ok": bool(buyer["apmc_licence"]), "real_check": False},
        {"label": "Payment within 7 days", "ok": buyer["payment_terms_days"] <= 7, "real_check": False},
    ]
    passed = sum(c["ok"] for c in checks)
    return {
        **{k: buyer[k] for k in ("id", "name", "type", "market_id", "commodities", "payment_terms_days")},
        "checks": checks,
        "verification_level": "demo-verified" if passed == len(checks) else "incomplete",
        "demo_data": True,
    }


class OrderBook:
    def __init__(self, max_orders: int = 500):
        self._orders: dict[str, dict[str, Any]] = {}
        self._ids = itertools.count(1001)
        self._max = max_orders

    def create(self, data: dict[str, Any]) -> dict[str, Any]:
        if len(self._orders) >= self._max:
            oldest = next(iter(self._orders))
            del self._orders[oldest]
        oid = f"MS-{next(self._ids)}"
        order = {
            "id": oid,
            **data,
            "state": "LISTED",
            "agreed_price_per_qtl": None,
            "events": [{"at": _now(), "state": "LISTED", "actor": data["seller_type"], "note": "Selling request created"}],
        }
        self._orders[oid] = order
        return order

    def get(self, oid: str) -> dict[str, Any]:
        if oid not in self._orders:
            raise OrderError("order not found")
        return self._orders[oid]

    def list(self) -> list[dict[str, Any]]:
        return list(reversed(self._orders.values()))

    def advance(self, oid: str, to: str, actor: str, note: str, agreed_price: float | None) -> dict[str, Any]:
        order = self.get(oid)
        current = order["state"]
        if to not in ALLOWED[current]:
            raise OrderError(f"cannot move from {current} to {to}")
        if actor not in ACTOR_FOR[to]:
            raise OrderError(f"{actor} cannot set {to}")
        if to == "OFFER_RECEIVED":
            if agreed_price is None:
                raise OrderError("an offer needs a price per quintal")
            order["agreed_price_per_qtl"] = agreed_price
        order["state"] = to
        order["events"].append({"at": _now(), "state": to, "actor": actor, "note": note})
        return order
