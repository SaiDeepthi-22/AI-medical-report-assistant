"""Compare two reports parameter by parameter. Reports facts only - no 'better/worse' judgement."""
from __future__ import annotations

import re

STABLE_PCT = 1.0  # changes smaller than this (in %) are shown as "Stable"


def _unit_key(unit: str | None) -> str:
    return re.sub(r"\s+", "", (unit or "").lower())


def compare_reports(params_a: list[dict], params_b: list[dict],
                    stable_pct: float = STABLE_PCT) -> dict:
    by_key_a = {p["key"]: p for p in params_a}
    by_key_b = {p["key"]: p for p in params_b}
    rows, unit_mismatch = [], []
    for key, a in by_key_a.items():
        b = by_key_b.get(key)
        if not b:
            continue
        if _unit_key(a.get("unit")) != _unit_key(b.get("unit")):
            unit_mismatch.append(a["name"])
            continue
        diff = b["value"] - a["value"]
        pct = (diff / a["value"] * 100) if a["value"] else None
        if diff == 0 or (pct is not None and abs(pct) < stable_pct):
            direction = "Stable"
        else:
            direction = "Increased" if diff > 0 else "Decreased"
        rows.append({
            "name": a["name"], "unit": a.get("unit") or "",
            "value_a": a["value"], "value_b": b["value"],
            "change": diff, "change_pct": pct, "direction": direction,
            "status_a": a["status"], "status_b": b["status"],
        })
    return {
        "rows": rows,
        "only_a": [p["name"] for k, p in by_key_a.items() if k not in by_key_b],
        "only_b": [p["name"] for k, p in by_key_b.items() if k not in by_key_a],
        "unit_mismatch": unit_mismatch,
    }
