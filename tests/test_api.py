import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("DATA_GOV_IN_API_KEY", raising=False)
    with TestClient(create_app()) as c:
        yield c


BODY = {"commodity": "onion", "quantity_qtl": 30, "origin_id": "niphad", "language": "en"}


def test_health_and_security_headers(client):
    r = client.get("/healthz")
    assert r.status_code == 200
    assert "default-src 'self'" in r.headers["content-security-policy"]
    assert r.headers["x-content-type-options"] == "nosniff"


def test_meta_and_ui(client):
    meta = client.get("/api/meta").json()
    assert {c["slug"] for c in meta["commodities"]} >= {"onion", "tomato"}
    assert meta["live_data_configured"] is False
    page = client.get("/")
    assert page.status_code == 200 and "<html lang=" in page.text


def test_compare_and_advice_fall_back_without_key(client):
    cmp_ = client.post("/api/compare", json=BODY).json()
    assert cmp_["mode"] == "sample" and cmp_["options"][0]["rank"] == 1
    adv = client.post("/api/advice", json={**BODY, "language": "hi"}).json()
    assert adv["source"] == "template" and adv["advice"]["headline"]


@pytest.mark.parametrize("patch", [{"quantity_qtl": -5}, {"commodity": "Onion;DROP"}, {"language": "xx"}, {"quantity_qtl": 99999}])
def test_invalid_input_rejected(client, patch):
    assert client.post("/api/compare", json={**BODY, **patch}).status_code == 422


def test_unknown_origin_is_422(client):
    assert client.post("/api/compare", json={**BODY, "origin_id": "atlantis"}).status_code == 422


def test_pool_endpoint(client):
    body = {"commodity": "onion", "market_id": "vashi", "origin_id": "niphad",
            "members": [{"name": "Ravi", "quantity_qtl": 12, "grade": "A"}, {"name": "Sita", "quantity_qtl": 30, "grade": "B"}]}
    out = client.post("/api/pool", json=body).json()
    assert out["pool_extra_total"] > 0 and out["price_verified"] is False


def test_order_lifecycle_and_conflicts(client):
    o = client.post("/api/orders", json={"commodity": "onion", "quantity_qtl": 20, "market_id": "pune",
                                          "seller_name": "Ravi", "buyer_id": "b1"}).json()
    assert o["state"] == "LISTED"
    bad = client.post(f"/api/orders/{o['id']}/advance", json={"to": "DELIVERED", "actor": "buyer"})
    assert bad.status_code == 409
    ok = client.post(f"/api/orders/{o['id']}/advance", json={"to": "OFFER_RECEIVED", "actor": "buyer", "agreed_price_per_qtl": 1800})
    assert ok.json()["state"] == "OFFER_RECEIVED"
    assert client.post("/api/orders/MS-0/advance", json={"to": "ACCEPTED", "actor": "farmer"}).status_code == 404
    assert len(client.get("/api/orders").json()) == 1


def test_buyers_are_labelled_demo(client):
    rows = client.get("/api/buyers", params={"commodity": "soyabean"}).json()
    assert rows and all(b["demo_data"] for b in rows)


def test_rate_limit(monkeypatch):
    monkeypatch.setenv("RATE_LIMIT_PER_MINUTE", "3")
    with TestClient(create_app()) as c:
        codes = [c.get("/api/meta").status_code for _ in range(5)]
    assert codes[:3] == [200, 200, 200] and 429 in codes[3:]
