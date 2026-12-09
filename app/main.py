"""FastAPI app: JSON API + static single-page UI."""

from __future__ import annotations

import logging
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import markets, pooling
from .catalog import COMMODITIES
from .config import STATIC_DIR, get_settings
from .data_sources import PriceStore
from .insights import generate_advice
from .models import CompareRequest, OrderAdvance, OrderCreate, PoolRequest
from .orders import OrderBook, OrderError, buyer_view, load_buyers
from .service import UnknownInput, compare

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")

SECURITY_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
        "connect-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'"
    ),
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "microphone=(self), camera=(), geolocation=()",
    "Cross-Origin-Opener-Policy": "same-origin",
}


def _configure_middleware(app: FastAPI, rate_limit_per_minute: int) -> None:
    """Attach gzip compression, per-IP API rate limiting, and security headers."""
    app.add_middleware(GZipMiddleware, minimum_size=800)
    hits: dict[str, deque[float]] = defaultdict(deque)

    @app.middleware("http")
    async def guard(request: Request, call_next):
        if request.url.path.startswith("/api/"):
            ip = request.client.host if request.client else "unknown"
            now = time.monotonic()
            window = hits[ip]
            while window and now - window[0] > 60:
                window.popleft()
            if len(window) >= rate_limit_per_minute:
                return JSONResponse({"detail": "Too many requests. Please wait a minute."}, status_code=429)
            window.append(now)
        response = await call_next(request)
        for key, value in SECURITY_HEADERS.items():
            response.headers.setdefault(key, value)
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response


def create_app() -> FastAPI:
    settings = get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.store = PriceStore(settings)
        app.state.orders = OrderBook(settings.max_orders)
        yield

    app = FastAPI(title="MANDISETU", version="1.0.0", lifespan=lifespan, docs_url="/api/docs", redoc_url=None)
    app.state.store = PriceStore(settings)
    app.state.orders = OrderBook(settings.max_orders)
    _configure_middleware(app, settings.rate_limit_per_minute)

    @app.get("/healthz")
    async def healthz() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/meta")
    async def meta() -> dict[str, Any]:
        return {
            "commodities": [
                {"slug": c["slug"], "name": c["name"], "aliases": c["aliases"]} for c in COMMODITIES.values()
            ],
            "origins": [{"id": o["id"], "name": o["name"], "state": o["state"]} for o in markets.list_origins()],
            "markets": [{"id": m["id"], "name": m["name"], "state": m["state"]} for m in markets.list_markets()],
            "live_data_configured": bool(settings.datagov_api_key),
            "ai_configured": bool(settings.gemini_api_key),
        }

    @app.post("/api/compare")
    async def compare_route(req: CompareRequest, request: Request) -> dict[str, Any]:
        try:
            return await compare(request.app.state.store, req)
        except UnknownInput as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/api/advice")
    async def advice_route(req: CompareRequest, request: Request) -> dict[str, Any]:
        try:
            result = await compare(request.app.state.store, req)
        except UnknownInput as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return await generate_advice(result, req.language, settings)

    @app.post("/api/pool")
    async def pool_route(req: PoolRequest, request: Request) -> dict[str, Any]:
        records, mode = await request.app.state.store.get_prices(req.commodity) if req.commodity in COMMODITIES else ([], "")
        match = next(
            (r for r in records if (m := markets.find_market(r.market)) and m["id"] == req.market_id),
            None,
        )
        if match is None:
            raise HTTPException(status_code=422, detail="no reported price for that market and commodity")
        try:
            out = pooling.simulate(req, match.modal_price)
        except UnknownInput as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        out["data_mode"] = mode
        out["price_verified"] = match.verified
        out["price_date"] = match.arrival_date.isoformat()
        return out

    @app.get("/api/buyers")
    async def buyers_route(commodity: str | None = None, market_id: str | None = None) -> list[dict[str, Any]]:
        rows = [
            buyer_view(b)
            for b in load_buyers()
            if (commodity is None or commodity in b["commodities"]) and (market_id is None or b["market_id"] == market_id)
        ]
        return rows

    @app.post("/api/orders", status_code=201)
    async def create_order(req: OrderCreate, request: Request) -> dict[str, Any]:
        if req.commodity not in COMMODITIES or markets.get_location(req.market_id) is None:
            raise HTTPException(status_code=422, detail="unknown commodity or market")
        if req.buyer_id and req.buyer_id not in {b["id"] for b in load_buyers()}:
            raise HTTPException(status_code=422, detail="unknown buyer")
        return request.app.state.orders.create(req.model_dump())

    @app.get("/api/orders")
    async def list_orders(request: Request) -> list[dict[str, Any]]:
        return request.app.state.orders.list()

    @app.post("/api/orders/{order_id}/advance")
    async def advance_order(order_id: str, req: OrderAdvance, request: Request) -> dict[str, Any]:
        try:
            return request.app.state.orders.advance(order_id, req.to, req.actor, req.note, req.agreed_price_per_qtl)
        except OrderError as exc:
            code = 404 if "not found" in str(exc) else 409
            raise HTTPException(status_code=code, detail=str(exc)) from exc

    @app.get("/api/prices/summary")
    async def prices_summary(request: Request) -> dict[str, Any]:
        summary: dict[str, Any] = {}
        for slug in COMMODITIES:
            records, mode = await request.app.state.store.get_prices(slug)
            if not records:
                summary[slug] = {"available": False, "mode": mode}
                continue
            latest = max(records, key=lambda r: r.arrival_date)
            m = markets.find_market(latest.market)
            summary[slug] = {
                "available": True,
                "mode": mode,
                "modal_price": latest.modal_price,
                "min_price": latest.min_price,
                "max_price": latest.max_price,
                "market": latest.market,
                "district": m["district"] if m else latest.state,
                "arrival_date": latest.arrival_date.isoformat(),
                "source": latest.source,
                "verified": latest.verified,
            }
        return summary

    @app.get("/")
    async def landing_page() -> FileResponse:
        return FileResponse(STATIC_DIR / "landing.html")

    @app.get("/app")
    async def app_page() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
    return app


app = create_app()
