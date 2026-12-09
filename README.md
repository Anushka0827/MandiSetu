# MANDISETU

> **Know what you will really keep.**

![MANDISETU — Indian farmer at an agricultural mandi](docs/images/farmer-hero.jpg)

Built for **PromptWars × HackAegis** (Problem Statement 2: *Transparent Markets & Collective Selling for Farmers*).

---

## Overview

Most agricultural price apps only show the highest displayed mandi rate. A farmer 200 km away does not keep that rate: transportation, commission, market fees, hamali (loading/unloading), spoilage, and payment-delay costs come off first.

**MANDISETU** is a farmer-first market intelligence and selling-assistance platform that ranks available mandis by **estimated net take-home per quintal**, visualizes every deduction, supports collective FPO truck pooling, and translates the entire experience into **English, हिन्दी (Hindi), and मराठी (Marathi)**.

---

## The Problem

A higher mandi price does not always mean higher earnings. Without accounting for distance, vehicle fill rate, commission, and shrinkage, farmers can travel farther for a higher headline rate and end up taking home less money.

## Our Solution — Four Integrated Pillars

1. **Price Intelligence** — Compare reported commodity prices (min, max, modal), reporting date, and data source across available mandis.
2. **Net Realization** — Estimate what remains after transport, commission, market fees, hamali, spoilage, and payment-delay cost, with editable assumptions.
3. **Collective Selling** — Simulate pooling produce from multiple FPO farmers into a shared truck to reduce per-quintal transport cost.
4. **Buyer Connectivity** — Browse potential buyers and track selling requests through an auditable state machine, clearly distinguishing sample profiles from confirmed transactions.

---

## Technology Stack

- **Backend:** Python 3.11, FastAPI, Pydantic, httpx, Uvicorn
- **Frontend:** HTML5, CSS3 (earthy green/cream/saffron/clay/sand palette), Vanilla JavaScript (zero build step)
- **AI & Data:** Google GenAI (`google-genai`) with numeric fact-checking fallback; data.gov.in Agmarknet adapter with bundled sample fallback
- **Testing:** `pytest` (28 tests)
- **Deployment:** Vercel (`vercel.json` with `@vercel/python`)

---

## Architecture

```mermaid
flowchart LR
  User["Farmer / Browser (EN, HI, MR + Voice)"] --> Landing["GET / (landing.html)"]
  User --> AppUI["GET /app (index.html + app.js)"]
  AppUI --> API["FastAPI (app/main.py via api/index.py)"]
  API --> Compare["service.py + costs.py"]
  API --> Pool["pooling.py"]
  API --> Orders["orders.py (OrderBook)"]
  API --> Advice["insights.py (Number-Grounded)"]
  Compare --> Prices["data_sources.py (PriceStore)"]
  Prices -->|DATA_GOV_IN_API_KEY| Agmarknet["data.gov.in Agmarknet API"]
  Prices -->|Fallback| Sample["data/sample_prices.json"]
  Advice -->|GEMINI_API_KEY| Gemini["Google Gemini"]
  Advice -->|Fallback| Rules["Rule-Based Summary"]
```

- `GET /` — Farmer-friendly landing page (`app/static/landing.html`, `landing.js`)
- `GET /app` — Working MANDISETU application (`app/static/index.html`, `app.js`, `i18n.js`)
- `GET /api/meta` — Supported commodities, origins, markets, and configuration flags
- `GET /api/prices/summary` — Latest available reported price summary per commodity
- `POST /api/compare` — Net realization ranking and cost breakdown (`app/service.py`, `app/costs.py`)
- `POST /api/advice` — Grounded selling advice in EN/HI/MR (`app/insights.py`)
- `POST /api/pool` — Collective truck-pooling simulation (`app/pooling.py`)
- `GET /api/buyers`, `GET/POST /api/orders` — Sample buyer directory and in-memory order state machine (`app/orders.py`)

---

## Data Sources & Transparency

- **Verified vs. Sample:** Only rows fetched from the government Agmarknet API (`DATA_GOV_IN_API_KEY`) are marked **VERIFIED**. Bundled fallback data is always labelled **SAMPLE**.
- **Estimates:** Net take-home amounts are **ESTIMATES** based on editable assumptions, not guaranteed prices or profit.
- **AI Guardrails:** Gemini only sees validated backend numbers; any ungrounded numeric claim is discarded in favour of a rule-based summary.

---

## Installation & Local Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env   # optional: add GEMINI_API_KEY and DATA_GOV_IN_API_KEY
```

### Environment Variables

See `.env.example`:
- `GEMINI_API_KEY` (optional) — Enables Gemini-powered selling advice
- `GEMINI_MODEL` (optional, default `gemini-2.5-flash`)
- `DATA_GOV_IN_API_KEY` (optional) — Enables live Agmarknet price fetching

Without API keys, the app still works using bundled sample prices and rule-based advice.

### Running Locally

```bash
uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000` for the landing page and `http://127.0.0.1:8000/app` for the application.

---

## Deploy to Vercel

1. Import `https://github.com/Anushka0827/MandiSetu` in Vercel (or run `vercel --prod`).
2. `vercel.json` routes all requests to `app/main.py` via `@vercel/python`.
3. Optionally configure `GEMINI_API_KEY`, `GEMINI_MODEL`, and `DATA_GOV_IN_API_KEY` in Vercel Project Settings → Environment Variables.

---

## Testing

```bash
pytest -q
```

Verified status: **28 passed** (`tests/test_api.py`, `tests/test_core.py`).

---

## Limitations & Future Scope

- **Order storage:** In-memory demo store (`OrderBook`); production requires persistent database storage.
- **Distances:** Straight-line × 1.3 approximation, not routed road distances.
- **Cost assumptions:** Default commission, fee, and transport rates vary by state and APMC; editable in the UI.
- **Buyer verification:** Format-level demo checks only; production requires GSTIN and APMC registry integration.
