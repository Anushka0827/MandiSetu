import asyncio
from datetime import date

import pytest

from app import markets
from app.catalog import COMMODITIES
from app.config import get_settings
from app.costs import Assumptions, net_per_quintal, transport_plan
from app.data_sources import PriceStore, parse_live_record
from app.insights import build_facts, extract_numbers, is_grounded, template_advice
from app.models import CompareRequest, PoolMember, PoolRequest
from app.orders import OrderBook, OrderError, gstin_format_ok
from app.pooling import simulate
from app.service import compare


def run(coro):
    return asyncio.run(coro)


@pytest.fixture()
def store():
    return PriceStore(get_settings())


# ---------- costs ----------
def test_pooling_beats_underfilled_vehicle():
    solo = transport_plan(8, 200)
    pooled = transport_plan(100, 200)
    assert pooled["per_qtl"] < solo["per_qtl"] / 3


def test_net_is_below_gross_and_breakdown_adds_up():
    c = COMMODITIES["tomato"]
    r = net_per_quintal(1600, c, 120, 30.0, Assumptions())
    parts = sum(r[k] for k in ("commission", "market_fee", "hamali", "transport", "shrinkage", "payment_delay"))
    assert r["net"] == pytest.approx(1600 - parts, abs=0.05)
    assert r["net"] < r["gross"]


def test_perishables_lose_more_on_long_trips():
    t, w = COMMODITIES["tomato"], COMMODITIES["wheat"]
    a = Assumptions()
    assert net_per_quintal(1000, t, 600, 0, a)["shrinkage"] > net_per_quintal(1000, w, 600, 0, a)["shrinkage"]


# ---------- data ----------
def test_live_parser_rejects_bad_rows():
    good = {"market": "Pune", "state": "Maharashtra", "commodity": "Onion", "arrival_date": "08/12/2026",
            "min_price": "1500", "max_price": "2100", "modal_price": "1800"}
    assert parse_live_record(good).verified is True
    assert parse_live_record({**good, "modal_price": "9000"}) is None  # modal outside range
    assert parse_live_record({**good, "arrival_date": "nonsense"}) is None
    assert parse_live_record({**good, "min_price": "NA"}) is None


def test_sample_is_never_marked_verified(store):
    records, mode = run(store.get_prices("onion"))
    assert mode == "sample"
    assert records and all(not r.verified and r.source == "sample-snapshot" for r in records)


# ---------- compare ----------
def test_compare_ranks_by_net_and_flags_headline_trap(store):
    req = CompareRequest(commodity="onion", quantity_qtl=30, origin_id="niphad")
    res = run(compare(store, req, today=date(2026, 12, 9)))
    nets = [o["net_per_qtl"]["base"] for o in res["options"]]
    assert nets == sorted(nets, reverse=True)
    assert all(o["net_per_qtl"]["low"] <= o["net_per_qtl"]["base"] <= o["net_per_qtl"]["high"] for o in res["options"])
    assert any(o["headline_rank"] != o["rank"] for o in res["options"])
    assert res["mode"] == "sample" and "ESTIMATES" in res["disclaimer"]


def test_compare_unknown_inputs(store):
    from app.service import UnknownInput
    with pytest.raises(UnknownInput):
        run(compare(store, CompareRequest(commodity="gold", quantity_qtl=5, origin_id="pune")))


# ---------- grounding ----------
def test_grounding_accepts_facts_and_rejects_invented_numbers(store):
    res = run(compare(store, CompareRequest(commodity="onion", quantity_qtl=30, origin_id="niphad")))
    facts = build_facts(res)
    top = facts["top_options_by_estimated_net"][0]
    ok = {"summary": f"{top['market']} gives about Rs {top['estimated_net_rs_per_quintal']:,} per quintal"}
    bad = {"summary": "You will earn Rs 987,654 extra"}
    assert is_grounded(ok, facts)
    assert not is_grounded(bad, facts)


def test_grounding_reads_devanagari_digits():
    assert 1800.0 in extract_numbers("भाव ₹१८०० प्रति क्विंटल")


@pytest.mark.parametrize("lang", ["en", "hi", "mr"])
def test_template_advice_is_grounded_in_every_language(store, lang):
    res = run(compare(store, CompareRequest(commodity="tomato", quantity_qtl=20, origin_id="junnar", language=lang)))
    assert is_grounded(template_advice(res, lang), build_facts(res))


# ---------- pooling ----------
def test_pool_increases_net_for_small_farmers():
    req = PoolRequest(commodity="onion", market_id="vashi", origin_id="niphad",
                      members=[PoolMember(name="A", quantity_qtl=10), PoolMember(name="B", quantity_qtl=25, grade="B"),
                               PoolMember(name="C", quantity_qtl=40)])
    out = simulate(req, 1900)
    assert out["pool_extra_total"] > 0
    assert all(m["pooled_net_per_qtl"] >= m["solo_net_per_qtl"] for m in out["members"])


# ---------- orders ----------
def make_order(book):
    return book.create({"commodity": "onion", "quantity_qtl": 20, "market_id": "pune", "seller_type": "farmer",
                        "seller_name": "Test", "buyer_id": None, "expected_net_per_qtl": 1700})


def test_order_happy_path():
    book = OrderBook()
    o = make_order(book)
    book.advance(o["id"], "OFFER_RECEIVED", "buyer", "", 1750)
    for to, actor in (("ACCEPTED", "farmer"), ("DISPATCHED", "farmer"), ("DELIVERED", "buyer"), ("PAYMENT_RECEIVED", "farmer")):
        book.advance(o["id"], to, actor, "", None)
    assert o["state"] == "PAYMENT_RECEIVED" and len(o["events"]) == 6


def test_order_rejects_skips_and_wrong_actor():
    book = OrderBook()
    o = make_order(book)
    with pytest.raises(OrderError):
        book.advance(o["id"], "DISPATCHED", "farmer", "", None)  # skipped steps
    with pytest.raises(OrderError):
        book.advance(o["id"], "OFFER_RECEIVED", "buyer", "", None)  # offer needs price
    book.advance(o["id"], "OFFER_RECEIVED", "buyer", "", 1700)
    with pytest.raises(OrderError):
        book.advance(o["id"], "ACCEPTED", "buyer", "", None)  # buyer cannot accept for farmer


def test_gstin_and_markets():
    assert gstin_format_ok("27ABCDE1234F1Z5") and not gstin_format_ok("BAD")
    assert markets.find_market("Lasalgaon(Niphad)")["id"] == "lasalgaon"
    assert markets.road_distance_km(markets.get_location("niphad"), markets.find_market("Pune")) > 100
