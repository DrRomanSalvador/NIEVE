#!/usr/bin/env python3
"""Summarize Lighthouse scores and field metrics without hiding budget misses."""
import json
import sys
from pathlib import Path

source = Path(sys.argv[1] if len(sys.argv) > 1 else "artifacts/lighthouse.json")
data = json.loads(source.read_text(encoding="utf-8"))
categories = data.get("categories", {})
audits = data.get("audits", {})
budgets = {
    "performance": (categories.get("performance", {}).get("score"), 0.70),
    "accessibility": (categories.get("accessibility", {}).get("score"), 0.90),
    "best-practices": (categories.get("best-practices", {}).get("score"), 0.90),
    "seo": (categories.get("seo", {}).get("score"), 0.90),
    "largest-contentful-paint-ms": (audits.get("largest-contentful-paint", {}).get("numericValue"), 4000),
    "cumulative-layout-shift": (audits.get("cumulative-layout-shift", {}).get("numericValue"), 0.10),
    "total-blocking-time-ms": (audits.get("total-blocking-time", {}).get("numericValue"), 600),
}
report = {}
for name, (value, limit) in budgets.items():
    passed = value is not None and (value >= limit if name in {"performance", "accessibility", "best-practices", "seo"} else value <= limit)
    report[name] = {"value": value, "budget": limit, "status": "within_budget" if passed else "budget_miss_or_unavailable"}
    print(f"{name}: value={value} budget={limit} status={report[name]['status']}")
Path("artifacts").mkdir(exist_ok=True)
Path("artifacts/lighthouse-budget-report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
