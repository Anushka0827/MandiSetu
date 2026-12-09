"""Commodity catalogue and the cost assumptions that go with each crop.

Every number here is an EDITABLE ASSUMPTION, not a verified fact. Real values vary by
state, APMC rules and season. The UI labels them as assumptions.
"""

from __future__ import annotations

from typing import TypedDict


class Commodity(TypedDict):
    slug: str
    name: dict[str, str]
    agmarknet_name: str
    shrink_pct_per_24h: float  # produce lost to spoilage/weight loss per 24h in transit
    commission_pct: float  # arhtiya / commission agent cut (assumption)
    market_fee_pct: float  # APMC market fee (assumption)
    storable: bool
    aliases: list[str]  # spoken / typed names for voice input


COMMODITIES: dict[str, Commodity] = {
    "onion": {
        "slug": "onion",
        "name": {"en": "Onion", "hi": "प्याज़", "mr": "कांदा"},
        "agmarknet_name": "Onion",
        "shrink_pct_per_24h": 0.7,
        "commission_pct": 4.0,
        "market_fee_pct": 1.0,
        "storable": True,
        "aliases": ["onion", "pyaz", "pyaaz", "प्याज", "प्याज़", "कांदा", "कांदे", "kanda"],
    },
    "tomato": {
        "slug": "tomato",
        "name": {"en": "Tomato", "hi": "टमाटर", "mr": "टोमॅटो"},
        "agmarknet_name": "Tomato",
        "shrink_pct_per_24h": 3.0,
        "commission_pct": 6.0,
        "market_fee_pct": 1.0,
        "storable": False,
        "aliases": ["tomato", "tamatar", "टमाटर", "टोमॅटो", "टोमाटो"],
    },
    "potato": {
        "slug": "potato",
        "name": {"en": "Potato", "hi": "आलू", "mr": "बटाटा"},
        "agmarknet_name": "Potato",
        "shrink_pct_per_24h": 0.5,
        "commission_pct": 4.0,
        "market_fee_pct": 1.0,
        "storable": True,
        "aliases": ["potato", "aloo", "alu", "आलू", "बटाटा", "batata"],
    },
    "soyabean": {
        "slug": "soyabean",
        "name": {"en": "Soyabean", "hi": "सोयाबीन", "mr": "सोयाबीन"},
        "agmarknet_name": "Soyabean",
        "shrink_pct_per_24h": 0.1,
        "commission_pct": 2.0,
        "market_fee_pct": 1.0,
        "storable": True,
        "aliases": ["soyabean", "soybean", "soya", "सोयाबीन"],
    },
    "wheat": {
        "slug": "wheat",
        "name": {"en": "Wheat", "hi": "गेहूं", "mr": "गहू"},
        "agmarknet_name": "Wheat",
        "shrink_pct_per_24h": 0.1,
        "commission_pct": 2.0,
        "market_fee_pct": 1.0,
        "storable": True,
        "aliases": ["wheat", "gehu", "gehun", "गेहूं", "गेहू", "गहू"],
    },
    "pomegranate": {
        "slug": "pomegranate",
        "name": {"en": "Pomegranate", "hi": "अनार", "mr": "डाळिंब"},
        "agmarknet_name": "Pomegranate",
        "shrink_pct_per_24h": 1.5,
        "commission_pct": 6.0,
        "market_fee_pct": 1.0,
        "storable": False,
        "aliases": ["pomegranate", "anar", "अनार", "डाळिंब", "dalimb"],
    },
}


def get_commodity(slug: str) -> Commodity | None:
    return COMMODITIES.get(slug)
