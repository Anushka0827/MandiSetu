"""Runtime settings, read from environment variables (never hard-code secrets)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
STATIC_DIR = Path(__file__).resolve().parent / "static"


@dataclass(frozen=True)
class Settings:
    gemini_api_key: str
    gemini_model: str
    datagov_api_key: str
    datagov_resource_id: str
    cache_ttl_seconds: int
    rate_limit_per_minute: int
    max_orders: int


def get_settings() -> Settings:
    return Settings(
        gemini_api_key=os.getenv("GEMINI_API_KEY", ""),
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
        datagov_api_key=os.getenv("DATA_GOV_IN_API_KEY", ""),
        # Verify this id on the data.gov.in dataset page ("API" tab) before relying on it.
        datagov_resource_id=os.getenv(
            "DATA_GOV_IN_RESOURCE_ID", "9ef84268-d588-465a-a308-a864a43d0070"
        ),
        cache_ttl_seconds=int(os.getenv("CACHE_TTL_SECONDS", "900")),
        rate_limit_per_minute=int(os.getenv("RATE_LIMIT_PER_MINUTE", "120")),
        max_orders=int(os.getenv("MAX_ORDERS", "500")),
    )
