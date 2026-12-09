# MANDISETU - know what you will really keep

PromptWars x HackAegis, Problem Statement 2: *Transparent Markets & Collective Selling for Farmers*.

Most price apps show the highest mandi price. A farmer 200 km away does not keep that price: transport,
commission, market fee, loading, spoilage and late payment come off first. MANDISETU ranks markets by
**estimated net take-home per quintal**, shows every deduction, and labels every number as
verified data, estimate, or AI suggestion.

## What it does

| Requirement | Where it lives |
|---|---|
| Market price intelligence (market, commodity, grade, unit, date) | `app/data_sources.py`, option cards in the UI |
| Price comparison by location, commodity, grade, quantity | `POST /api/compare`, `app/service.py` |
| AI selling recommendations (Gemini) | `app/insights.py`, `POST /api/advice` |
| Net realization estimation | `app/costs.py` (every assumption is shown and editable) |
| Collective selling for FPOs | `app/pooling.py`, `POST /api/pool` |
| Buyer connectivity | `GET /api/buyers` (demo directory, clearly labelled) |
| Order and transaction tracking | `app/orders.py` state machine with audit trail |
| Multilingual accessibility | English, Hindi, Marathi UI + AI advice in the chosen language, voice input and read-aloud |

## Honesty by design

* Only rows fetched from the government API are marked **VERIFIED**. Bundled sample data is always labelled **SAMPLE**.
* Net amounts are **ESTIMATES** from editable assumptions. No price forecasts are made.
* Gemini only sees validated numbers and must quote only those. Every number in its answer is checked
  against the facts; if it invents one, the answer is discarded and a rule-based summary is shown.
* Buyer "verification" in this prototype is a format check on demo data. Real rollout needs GST and APMC registry lookups.

## Run locally

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env   # optional: add GEMINI_API_KEY and DATA_GOV_IN_API_KEY
export $(grep -v '^#' .env | xargs) 2>/dev/null
uvicorn app.main:app --reload
pytest -q
```

Without keys the app still works: rule-based advice and clearly labelled sample prices.

## Deploy to Vercel

1. Import the GitHub repository (`https://github.com/Anushka0827/MandiSetu`) in Vercel, or run `vercel --prod` from the project root.
2. Vercel uses `vercel.json` to route all requests to `app/main.py` via `@vercel/python`.
3. Optionally configure `GEMINI_API_KEY`, `GEMINI_MODEL` (e.g. `gemini-2.5-flash`), and `DATA_GOV_IN_API_KEY` in Vercel Project Settings -> Environment Variables.

## Limitations (stated openly)

* Order book is in memory (demo). Production would use Firestore or Cloud SQL.
* Distances are straight-line x 1.3, not routed road distance.
* Cost rates are assumptions and vary by state and APMC; the UI lets the farmer change them.
* The live data adapter depends on the data.gov.in resource being available; the sample fallback keeps the demo working.

See `PROMPT_LOG.md` for how the prompts were designed.
