"""Request/response models. Strict validation keeps free text out of prompts and logs."""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

Language = Literal["en", "hi", "mr"]
Slug = Field(pattern=r"^[a-z_]{2,30}$")
LocId = Field(pattern=r"^[a-z0-9_]{2,40}$")


class PriceRecord(BaseModel):
    market: str
    state: str
    district: str = ""
    commodity: str
    variety: str = ""
    grade: str = ""
    unit: str = "Rs/Quintal"
    arrival_date: date
    min_price: float
    max_price: float
    modal_price: float
    source: Literal["agmarknet-live", "sample-snapshot"]
    verified: bool


class AssumptionOverrides(BaseModel):
    commission_pct: float | None = Field(default=None, ge=0, le=15)
    market_fee_pct: float | None = Field(default=None, ge=0, le=5)
    payment_delay_days: float | None = Field(default=None, ge=0, le=60)
    hamali_per_qtl: float | None = Field(default=None, ge=0, le=100)
    transport_rate_multiplier: float | None = Field(default=None, ge=0.5, le=2.0)


class CompareRequest(BaseModel):
    commodity: str = Slug
    quantity_qtl: float = Field(gt=0, le=5000)
    origin_id: str = LocId
    language: Language = "en"
    assumptions: AssumptionOverrides | None = None


class PoolMember(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    quantity_qtl: float = Field(gt=0, le=2000)
    grade: Literal["A", "B", "C"] = "A"


class PoolRequest(BaseModel):
    commodity: str = Slug
    market_id: str = LocId
    origin_id: str = LocId
    members: list[PoolMember] = Field(min_length=1, max_length=25)
    assumptions: AssumptionOverrides | None = None


OrderState = Literal[
    "LISTED",
    "OFFER_RECEIVED",
    "ACCEPTED",
    "DISPATCHED",
    "DELIVERED",
    "PAYMENT_RECEIVED",
    "REJECTED",
    "CANCELLED",
]
Actor = Literal["farmer", "fpo", "buyer", "system"]


class OrderCreate(BaseModel):
    commodity: str = Slug
    quantity_qtl: float = Field(gt=0, le=5000)
    market_id: str = LocId
    seller_type: Literal["farmer", "fpo"] = "farmer"
    seller_name: str = Field(min_length=1, max_length=60)
    buyer_id: str | None = Field(default=None, pattern=r"^[a-z0-9_]{1,20}$")
    expected_net_per_qtl: float | None = Field(default=None, ge=0, le=100000)


class OrderAdvance(BaseModel):
    to: OrderState
    actor: Actor
    note: str = Field(default="", max_length=140)
    agreed_price_per_qtl: float | None = Field(default=None, gt=0, le=100000)
