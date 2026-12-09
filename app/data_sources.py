"""Price data: live Agmarknet (via data.gov.in) with an honestly-labelled sample fallback.

Rule: only records fetched from the government API are ever marked verified=True.
Sample data is always labelled as a sample so it cannot be mistaken for real prices.
"""

from __future__ import annotations

import json
import logging
import time
from datetime import date, datetime
from typing import Any

import httpx

from .catalog import COMMODITIES
from .config import DATA_DIR, Settings
from .models import PriceRecord

log = logging.getLogger("mandisetu.data")
API_URL = "https://api.data.gov.in/resource/{rid}"


def _to_float(value: Any) -> float | None:
    try:
        number = float(str(value).replace(",", "").strip())
    except (TypeError, ValueError):
        return None
    return number if number > 0 else None


def _to_date(value: Any) -> date | None:
    text = str(value or "").strip()
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def parse_live_record(raw: dict[str, Any]) -> PriceRecord | None:
    """Defensive parser: drop anything incomplete rather than guess."""
    low, high, modal = (
        _to_float(raw.get("min_price")),
        _to_float(raw.get("max_price")),
        _to_float(raw.get("modal_price")),
    )
    when = _to_date(raw.get("arrival_date"))
    market, commodity = (raw.get("market") or "").strip(), (raw.get("commodity") or "").strip()
    if None in (low, high, modal) or when is None or not market or not commodity:
        return None
    if not (low <= modal <= high):  # internally inconsistent -> do not trust
        return None
    return PriceRecord(
        market=market,
        state=(raw.get("state") or "").strip(),
        district=(raw.get("district") or "").strip(),
        commodity=commodity,
        variety=(raw.get("variety") or "").strip(),
        grade=(raw.get("grade") or "").strip(),
        arrival_date=when,
        min_price=low,
        max_price=high,
        modal_price=modal,
        source="agmarknet-live",
        verified=True,
    )


def load_sample() -> list[PriceRecord]:
    with (DATA_DIR / "sample_prices.json").open(encoding="utf-8") as fh:
        payload = json.load(fh)
    out = []
    for raw in payload["records"]:
        out.append(
            PriceRecord(
                market=raw["market"],
                state=raw["state"],
                district=raw.get("district", ""),
                commodity=raw["commodity"],
                variety=raw.get("variety", ""),
                grade=raw.get("grade", ""),
                unit=raw.get("unit", "Rs/Quintal"),
                arrival_date=_to_date(raw["arrival_date"]) or date.today(),
                min_price=raw["min_price"],
                max_price=raw["max_price"],
                modal_price=raw["modal_price"],
                source="sample-snapshot",
                verified=False,
            )
        )
    return out


def latest_per_market(records: list[PriceRecord]) -> list[PriceRecord]:
    """One row per market: newest date first, FAQ grade preferred."""
    best: dict[str, PriceRecord] = {}
    for rec in records:
        key = rec.market.lower()
        cur = best.get(key)
        rank = (rec.arrival_date, rec.grade.upper() == "FAQ")
        if cur is None or rank > (cur.arrival_date, cur.grade.upper() == "FAQ"):
            best[key] = rec
    return list(best.values())


class PriceStore:
    def __init__(self, settings: Settings, client: httpx.AsyncClient | None = None):
        self._settings = settings
        self._client = client
        self._cache: dict[str, tuple[float, list[PriceRecord], str]] = {}

    async def _fetch_live(self, commodity_slug: str) -> list[PriceRecord] | None:
        cfg = self._settings
        if not cfg.datagov_api_key:
            return None
        params = {
            "api-key": cfg.datagov_api_key,
            "format": "json",
            "limit": "1000",
            "filters[commodity]": COMMODITIES[commodity_slug]["agmarknet_name"],
        }
        url = API_URL.format(rid=cfg.datagov_resource_id)
        try:
            client = self._client or httpx.AsyncClient(timeout=8.0)
            try:
                resp = await client.get(url, params=params)
            finally:
                if self._client is None:
                    await client.aclose()
            resp.raise_for_status()
            rows = resp.json().get("records", [])
        except (httpx.HTTPError, ValueError) as exc:
            log.warning("live price fetch failed: %s", type(exc).__name__)
            return None
        parsed = [r for r in (parse_live_record(row) for row in rows) if r]
        return parsed or None

    async def get_prices(self, commodity_slug: str) -> tuple[list[PriceRecord], str]:
        """Returns (one row per market, mode) where mode is 'live' or 'sample'."""
        now = time.monotonic()
        hit = self._cache.get(commodity_slug)
        if hit and now - hit[0] < self._settings.cache_ttl_seconds:
            return hit[1], hit[2]
        live = await self._fetch_live(commodity_slug)
        if live:
            records, mode = latest_per_market(live), "live"
        else:
            name = COMMODITIES[commodity_slug]["agmarknet_name"].lower()
            sample = [r for r in load_sample() if r.commodity.lower() == name]
            records, mode = latest_per_market(sample), "sample"
        self._cache[commodity_slug] = (now, records, mode)
        return records, mode
