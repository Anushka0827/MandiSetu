"""Market and origin locations plus approximate road distances."""

from __future__ import annotations

import json
import math
import re
from functools import lru_cache
from typing import Any

from .config import DATA_DIR

ROAD_FACTOR = 1.3  # road km is roughly 1.3x straight-line km (assumption)


@lru_cache(maxsize=1)
def _load() -> dict[str, Any]:
    with (DATA_DIR / "markets.json").open(encoding="utf-8") as fh:
        return json.load(fh)


def normalize_name(name: str) -> str:
    """'Lasalgaon(Niphad)' -> 'lasalgaon'; 'Mumbai (Vashi APMC)' -> 'mumbai'."""
    name = re.sub(r"\(.*?\)", "", name or "")
    return re.sub(r"[^a-z]", "", name.lower())


def list_markets() -> list[dict[str, Any]]:
    return list(_load()["markets"])


def list_origins() -> list[dict[str, Any]]:
    return list(_load()["origins"]) + list(_load()["markets"])


def get_location(location_id: str) -> dict[str, Any] | None:
    for item in list_origins():
        if item["id"] == location_id:
            return item
    return None


def find_market(name: str) -> dict[str, Any] | None:
    key = normalize_name(name)
    if not key:
        return None
    for market in _load()["markets"]:
        names = [market["name"], *market.get("aliases", [])]
        if key in {normalize_name(n) for n in names}:
            return market
    return None


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    radius = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = p2 - p1
    dlmb = math.radians(lng2 - lng1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlmb / 2) ** 2
    return 2 * radius * math.asin(math.sqrt(a))


def road_distance_km(origin: dict[str, Any], market: dict[str, Any]) -> float:
    straight = haversine_km(origin["lat"], origin["lng"], market["lat"], market["lng"])
    return round(straight * ROAD_FACTOR, 1)
