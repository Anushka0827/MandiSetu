"""Regenerate data/markets.json, data/sample_prices.json and data/buyers.json.

The price file is ILLUSTRATIVE SAMPLE DATA for demos and tests. It is not real market data.
Run from the repo root:  python scripts/generate_data.py
"""

import hashlib
import json
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
DATA.mkdir(exist_ok=True)

MARKETS = [
    ("pune", "Pune", "Maharashtra", 18.5204, 73.8567, []),
    ("lasalgaon", "Lasalgaon", "Maharashtra", 20.14, 74.24, ["Lasalgaon(Niphad)"]),
    ("nashik", "Nashik", "Maharashtra", 19.9975, 73.7898, []),
    ("pimpalgaon", "Pimpalgaon Baswant", "Maharashtra", 20.17, 73.98, ["Pimpalgaon(Baswant)"]),
    ("vashi", "Mumbai (Vashi APMC)", "Maharashtra", 19.077, 72.999, ["Vashi", "Mumbai"]),
    ("nagpur", "Nagpur", "Maharashtra", 21.1458, 79.0882, []),
    ("kolhapur", "Kolhapur", "Maharashtra", 16.705, 74.2433, []),
    ("solapur", "Solapur", "Maharashtra", 17.6599, 75.9064, []),
    ("ahmednagar", "Ahmednagar", "Maharashtra", 19.0948, 74.748, ["Ahilyanagar"]),
    ("satara", "Satara", "Maharashtra", 17.6805, 74.0183, []),
    ("latur", "Latur", "Maharashtra", 18.4088, 76.5604, []),
    ("sambhajinagar", "Chh. Sambhajinagar", "Maharashtra", 19.8762, 75.3433, ["Aurangabad"]),
    ("sangli", "Sangli", "Maharashtra", 16.8524, 74.5815, []),
    ("jalgaon", "Jalgaon", "Maharashtra", 21.0077, 75.5626, []),
    ("indore", "Indore", "Madhya Pradesh", 22.7196, 75.8577, []),
    ("ahmedabad", "Ahmedabad", "Gujarat", 23.0225, 72.5714, []),
    ("hyderabad", "Hyderabad", "Telangana", 17.385, 78.4867, []),
    ("bengaluru", "Bengaluru", "Karnataka", 12.9716, 77.5946, ["Bangalore"]),
    ("delhi", "Delhi (Azadpur)", "Delhi", 28.7041, 77.1025, ["Azadpur"]),
]
ORIGINS = [
    ("baramati", "Baramati", "Maharashtra", 18.15, 74.58),
    ("junnar", "Junnar", "Maharashtra", 19.21, 73.88),
    ("niphad", "Niphad", "Maharashtra", 20.08, 74.11),
    ("sinnar", "Sinnar", "Maharashtra", 19.85, 74.0),
    ("pandharpur", "Pandharpur", "Maharashtra", 17.68, 75.33),
    ("karad", "Karad", "Maharashtra", 17.29, 74.18),
    ("beed", "Beed", "Maharashtra", 18.99, 75.76),
    ("akola", "Akola", "Maharashtra", 20.71, 77.0),
]
BASE = {"Onion": 1800, "Tomato": 1600, "Potato": 1500, "Soyabean": 4600, "Wheat": 2750, "Pomegranate": 7500}
TIER = {"lasalgaon": 0.94, "pimpalgaon": 0.95, "nashik": 0.97, "pune": 1.04, "vashi": 1.10, "delhi": 1.20,
        "ahmedabad": 1.06, "indore": 1.0, "hyderabad": 1.08, "bengaluru": 1.12, "nagpur": 1.0}

BUYERS = [
    {"id": "b1", "name": "Shree Ganesh Traders (demo)", "type": "APMC trader", "market_id": "pune",
     "commodities": ["onion", "potato", "tomato"], "gstin": "27ABCDE1234F1Z5", "apmc_licence": "DEMO-PUN-0142",
     "payment_terms_days": 2, "completed_deals_demo": 48},
    {"id": "b2", "name": "Nashik Agro Exports (demo)", "type": "Exporter", "market_id": "lasalgaon",
     "commodities": ["onion", "pomegranate"], "gstin": "27PQRSX9876L1Z2", "apmc_licence": "DEMO-NSK-0307",
     "payment_terms_days": 7, "completed_deals_demo": 31},
    {"id": "b3", "name": "Vashi Fresh Mart (demo)", "type": "Wholesaler", "market_id": "vashi",
     "commodities": ["tomato", "onion", "potato", "pomegranate"], "gstin": "27LMNOP5555K1Z9",
     "apmc_licence": "DEMO-VSH-0991", "payment_terms_days": 3, "completed_deals_demo": 77},
    {"id": "b4", "name": "Latur Soya Processors (demo)", "type": "Processor", "market_id": "latur",
     "commodities": ["soyabean"], "gstin": "27ZZZZZ0000A1Z1", "apmc_licence": "", "payment_terms_days": 5,
     "completed_deals_demo": 12},
    {"id": "b5", "name": "Indore Grain House (demo)", "type": "Wholesaler", "market_id": "indore",
     "commodities": ["wheat", "soyabean"], "gstin": "23ABCDE1234F1Z5", "apmc_licence": "DEMO-IND-0555",
     "payment_terms_days": 4, "completed_deals_demo": 60},
]


def main() -> None:
    markets = {
        "markets": [{"id": i, "name": n, "state": s, "lat": a, "lng": b, "aliases": al} for i, n, s, a, b, al in MARKETS],
        "origins": [{"id": i, "name": n, "state": s, "lat": a, "lng": b, "aliases": []} for i, n, s, a, b in ORIGINS],
    }
    (DATA / "markets.json").write_text(json.dumps(markets, indent=1, ensure_ascii=False), encoding="utf-8")

    records = []
    for commodity, base in BASE.items():
        for mid, name, state, *_ in MARKETS:
            h = int(hashlib.sha256(f"{commodity}{mid}".encode()).hexdigest()[:6], 16) / 0xFFFFFF
            modal = round(base * TIER.get(mid, 1.0) * (0.94 + 0.12 * h) / 10) * 10
            records.append({
                "market": name, "state": state, "district": "", "commodity": commodity, "variety": "Local",
                "grade": "FAQ", "arrival_date": "2026-12-08",
                "min_price": round(modal * (0.86 + 0.04 * h) / 10) * 10,
                "max_price": round(modal * (1.08 + 0.05 * h) / 10) * 10,
                "modal_price": modal, "unit": "Rs/Quintal",
            })
    note = "ILLUSTRATIVE SAMPLE DATA for demos/tests. Not real market prices."
    (DATA / "sample_prices.json").write_text(json.dumps({"_note": note, "records": records}, indent=1), encoding="utf-8")

    note = "DEMO buyer directory. Real verification needs GST portal + APMC licence lookups."
    (DATA / "buyers.json").write_text(json.dumps({"_note": note, "buyers": BUYERS}, indent=1), encoding="utf-8")
    print(f"wrote {len(records)} sample records")


if __name__ == "__main__":
    main()
