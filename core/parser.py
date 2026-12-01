"""Turn raw report text into structured lab values.

Design rules (from the project's medical-safety requirements):
  * only values literally present in the text are extracted - nothing is invented;
  * the reference range printed in the report always wins; the generic fallback range from the
    original analyzer is used only when the report prints none, and is labelled as such;
  * a value is classified Low / Normal / High purely by comparing it with a range.
"""
from __future__ import annotations

import re
from datetime import datetime

import pandas as pd

from .ranges import DEFAULT_RANGES, canonical_key, display_name, is_known_test, normalize_name

NUM = r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?"

_UNIT_WORDS = r"(?:(?:million|millions|thousand|thousands|lakhs?|cells)\s+)*"
_UNIT_CORE = (r"(?:[A-Za-zµμ]{1,12}\s?/\s?[A-Za-zµμ0-9]{1,6}|/\s?[A-Za-zµμ0-9]{1,6}"
              r"|%|fL|fl|pg)")
UNIT_RE = re.compile(rf"^\s*(?P<unit>{_UNIT_WORDS}(?:x\s*)?(?:10\^\d\s*)?{_UNIT_CORE})(?![A-Za-z])",
                     re.I)

RANGE_DASH = re.compile(rf"(?P<lo>{NUM})\s*(?:-|\bto\b)\s*(?P<hi>{NUM})", re.I)
RANGE_LT = re.compile(rf"(?:<=|<|≤|\bup\s*to\b|\bupto\b|\bless\s+than\b|\bbelow\b)\s*(?P<v>{NUM})",
                      re.I)
RANGE_GT = re.compile(rf"(?:>=|>|≥|\babove\b|\bgreater\s+than\b|\bmore\s+than\b)\s*(?P<v>{NUM})",
                      re.I)
FLAG_RE = re.compile(r"(?:^|\s)(High|Low|Normal|Borderline(?: High| Low)?|Abnormal|Critical|HH|LL|H|L)\s*$",
                     re.I)
VALUE_RE = re.compile(rf"(?<![\w.<>])(?P<v>{NUM})(?![\d])")

# Lines that start like this are administrative, not results.
SKIP_PREFIXES = (
    "patient", "name", "age", "gender", "sex", "date", "report date", "dob", "phone", "mobile",
    "contact", "email", "id", "uhid", "mrn", "address", "doctor", "dr ", "referred", "ref ",
    "sample", "collected", "page", "lab ", "laboratory", "hospital", "note", "comment",
    "interpretation", "clinical observation", "observation", "reg", "registration", "bill",
    "invoice", "accession", "barcode", "time", "receipt",
)

STATUSES = ("Low", "Normal", "High", "No range")


def _normalize_line(line: str) -> str:
    line = line.replace("–", "-").replace("—", "-").replace("−", "-").replace("\u00a0", " ")
    line = line.replace("|", " ")
    return re.sub(r"[ \t]+", " ", line).strip()


def _to_float(s: str) -> float:
    return float(s.replace(",", ""))


def format_range(low, high, low_strict=False, high_strict=False) -> str:
    def f(x):
        return f"{x:g}"
    if low is not None and high is not None:
        return f"{f(low)} - {f(high)}"
    if high is not None:
        return f"{'<' if high_strict else '<='} {f(high)}"
    if low is not None:
        return f"{'>' if low_strict else '>='} {f(low)}"
    return "not available"


def classify(value: float, low, high, low_strict=False, high_strict=False) -> str:
    if low is None and high is None:
        return "No range"
    if low is not None and (value < low or (low_strict and value <= low)):
        return "Low"
    if high is not None and (value > high or (high_strict and value >= high)):
        return "High"
    return "Normal"


def _parse_range(text: str):
    """Return (low, high, low_strict, high_strict, matched_text) or None."""
    m = RANGE_DASH.search(text)
    if m:
        lo, hi = _to_float(m.group("lo")), _to_float(m.group("hi"))
        if lo < hi:
            return lo, hi, False, False, m.group(0)
    m = RANGE_LT.search(text)
    if m:
        token = m.group(0).lower()
        strict = not (token.startswith("<=") or token.startswith("≤") or token.startswith("up"))
        return None, _to_float(m.group("v")), False, strict, m.group(0)
    m = RANGE_GT.search(text)
    if m:
        token = m.group(0).lower()
        strict = not (token.startswith(">=") or token.startswith("≥"))
        return _to_float(m.group("v")), None, strict, False, m.group(0)
    return None


def parse_line(raw_line: str) -> dict | None:
    line = _normalize_line(raw_line)
    if not line or len(line) > 200:
        return None
    low_line = line.lower()
    if low_line.startswith(SKIP_PREFIXES):
        return None

    for m in VALUE_RE.finditer(line):
        before = line[: m.start()]
        # ignore comparison-style results such as "<0.5" - we cannot treat them as exact values
        if before.rstrip().endswith(("<", ">")):
            continue
        name_part = re.sub(r"^\d+[.)]\s+", "", before).strip(" :=-.…_\t")
        unit_in_name = None
        paren = re.search(r"\(([^()]*)\)\s*$", name_part)
        if paren and UNIT_RE.match(paren.group(1)) and UNIT_RE.match(paren.group(1)).end() == len(paren.group(1)):
            unit_in_name = paren.group(1).strip()
            name_part = name_part[: paren.start()].strip(" :=-.")
        if len(re.findall(r"[A-Za-z]", name_part)) < 2 or not name_part[0].isalpha() and not name_part[0].isdigit():
            continue
        if len(name_part) > 60 or len(name_part.split()) > 7:
            continue
        if normalize_name(name_part).startswith(tuple(p.strip() for p in SKIP_PREFIXES)):
            continue

        value = _to_float(m.group("v"))
        rest = line[m.end():].strip()

        unit = unit_in_name
        um = UNIT_RE.match(rest)
        if um:
            unit = um.group("unit").strip()
            rest = rest[um.end():].strip()

        rng = _parse_range(rest)
        leftover = rest
        if rng:
            leftover = rest.replace(rng[4], " ", 1).strip()
        if unit is None:
            um = UNIT_RE.match(leftover)
            if um:
                unit = um.group("unit").strip()
                leftover = leftover[um.end():].strip()
        flag_m = FLAG_RE.search(leftover)
        reported_flag = flag_m.group(1).upper() if flag_m and len(flag_m.group(1)) <= 2 \
            else (flag_m.group(1).title() if flag_m else None)

        if not (unit or rng or is_known_test(name_part)):
            continue  # looks like ordinary prose or a stray number

        key = canonical_key(name_part)
        low = high = None
        low_strict = high_strict = False
        range_source = "none"
        if rng:
            low, high, low_strict, high_strict = rng[0], rng[1], rng[2], rng[3]
            range_source = "report"
        elif key in DEFAULT_RANGES:
            low, high = DEFAULT_RANGES[key]
            range_source = "default"

        return {
            "name": display_name(name_part),
            "key": key,
            "value": value,
            "unit": unit,
            "ref_low": low,
            "ref_high": high,
            "low_strict": int(low_strict),
            "high_strict": int(high_strict),
            "range_source": range_source,
            "reported_flag": reported_flag,
            "status": classify(value, low, high, low_strict, high_strict),
            "raw_line": raw_line.strip(),
        }
    return None


def parse_report(text: str) -> tuple[list[dict], list[str]]:
    """Return (parameters, warnings). One entry per test; first occurrence wins."""
    params: list[dict] = []
    seen: dict[str, dict] = {}
    warnings: list[str] = []
    for raw in text.splitlines():
        p = parse_line(raw)
        if not p:
            continue
        if p["key"] in seen:
            if seen[p["key"]]["value"] != p["value"]:
                warnings.append(
                    f"'{p['name']}' appears more than once with different values; "
                    f"only the first ({seen[p['key']]['value']:g}) was kept."
                )
            continue
        seen[p["key"]] = p
        params.append(p)
    if any(p["range_source"] == "default" for p in params):
        warnings.append(
            "For some tests the report printed no reference range, so a generic default range "
            "was used. These are marked 'default' and may not match your laboratory."
        )
    return params, warnings


_DATE_PATTERNS = (
    r"(\d{1,2}[\s/.\-][A-Za-z]{3,9}[\s/.\-,]*\d{2,4})",
    r"(\d{1,2}[/.\-]\d{1,2}[/.\-]\d{2,4})",
    r"([A-Za-z]{3,9}\s+\d{1,2},?\s+\d{4})",
)
_DATE_LABELS = (
    r"report(?:ed)?\s*date", r"date\s*of\s*report", r"collection\s*date", r"collected(?:\s*on)?",
    r"sample\s*date", r"date",
)


def extract_report_date(text: str) -> str | None:
    """Best-effort ISO date from labelled lines such as 'Report Date 07 Mar 2026'."""
    today = datetime.now().year + 1
    for label in _DATE_LABELS:
        for line in text.splitlines():
            low = line.lower()
            if "birth" in low or "dob" in low:
                continue
            m = re.search(label + r"\s*[:\-]?\s*(.+)", line, re.I)
            if not m:
                continue
            for pat in _DATE_PATTERNS:
                dm = re.search(pat, m.group(1))
                if dm:
                    ts = pd.to_datetime(dm.group(1).replace(",", " "), dayfirst=True,
                                        errors="coerce")
                    if pd.notna(ts) and 1990 <= ts.year <= today:
                        return ts.strftime("%Y-%m-%d")
    return None
