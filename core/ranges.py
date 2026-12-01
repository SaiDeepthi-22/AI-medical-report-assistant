"""Test-name aliases and *fallback* generic reference ranges.

The fallback ranges are the ones from the original AI-Based Medical Report Analyzer. They are
used ONLY when the uploaded report does not print its own reference range, and the app always
labels them as "default (not from your report)". Ranges differ between laboratories, ages and sexes.
"""
from __future__ import annotations

import re

# canonical key -> (display name, [aliases as they may appear in reports])
TESTS: dict[str, tuple[str, list[str]]] = {
    "hemoglobin": ("Hemoglobin", ["hemoglobin", "haemoglobin", "hb", "hgb", "hemoglobin hb"]),
    "wbc": ("WBC", ["wbc", "wbc count", "total wbc count", "total leukocyte count", "tlc",
                    "white blood cell count", "white blood cells", "leukocyte count"]),
    "rbc": ("RBC", ["rbc", "rbc count", "total rbc count", "red blood cell count",
                    "red blood cells"]),
    "platelets": ("Platelets", ["platelets", "platelet count", "plt"]),
    "glucose": ("Glucose", ["glucose", "blood glucose", "blood sugar"]),
    "fasting glucose": ("Fasting Glucose", ["fasting glucose", "glucose fasting",
                                             "fasting blood glucose", "fasting blood sugar",
                                             "fbs", "blood sugar fasting"]),
    "random glucose": ("Random Glucose", ["random glucose", "random blood sugar",
                                           "random blood glucose", "rbs", "glucose random"]),
    "total cholesterol": ("Total Cholesterol", ["total cholesterol", "cholesterol",
                                                 "cholesterol total", "serum cholesterol"]),
    "hdl": ("HDL", ["hdl", "hdl cholesterol", "hdl c", "cholesterol hdl"]),
    "ldl": ("LDL", ["ldl", "ldl cholesterol", "ldl c", "cholesterol ldl"]),
    "triglycerides": ("Triglycerides", ["triglycerides", "triglyceride", "tg"]),
    "creatinine": ("Creatinine", ["creatinine", "serum creatinine"]),
    "urea": ("Urea", ["urea", "blood urea", "serum urea"]),
    "sodium": ("Sodium", ["sodium", "na", "serum sodium"]),
    "potassium": ("Potassium", ["potassium", "k", "serum potassium"]),
    "tsh": ("TSH", ["tsh", "thyroid stimulating hormone"]),
    "hba1c": ("HbA1c", ["hba1c", "glycated hemoglobin", "glycosylated hemoglobin", "a1c"]),
    "alt": ("ALT (SGPT)", ["alt", "sgpt", "alt sgpt", "alanine aminotransferase"]),
    "ast": ("AST (SGOT)", ["ast", "sgot", "ast sgot", "aspartate aminotransferase"]),
    "bilirubin": ("Total Bilirubin", ["bilirubin", "total bilirubin", "bilirubin total"]),
    "vitamin d": ("Vitamin D", ["vitamin d", "25 oh vitamin d", "25 hydroxy vitamin d"]),
    "vitamin b12": ("Vitamin B12", ["vitamin b12", "b12", "cobalamin"]),
    "hematocrit": ("Hematocrit", ["hematocrit", "haematocrit", "hct", "pcv"]),
    "mcv": ("MCV", ["mcv"]),
    "esr": ("ESR", ["esr", "erythrocyte sedimentation rate"]),
    "crp": ("CRP", ["crp", "c reactive protein"]),
    "uric acid": ("Uric Acid", ["uric acid", "serum uric acid"]),
    "calcium": ("Calcium", ["calcium", "serum calcium"]),
}

# Original analyzer ranges, now keyed by canonical key. (low, high)
DEFAULT_RANGES: dict[str, tuple[float, float]] = {
    "hemoglobin": (12, 17),
    "wbc": (4000, 11000),
    "rbc": (4.2, 6.1),
    "platelets": (150000, 450000),
    "glucose": (70, 140),
    "total cholesterol": (125, 200),
    "hdl": (40, 60),
    "ldl": (0, 100),
    "triglycerides": (0, 150),
    "creatinine": (0.6, 1.3),
    "urea": (7, 20),
    "sodium": (135, 145),
    "potassium": (3.5, 5.0),
}

_ALIAS_TO_KEY = {alias: key for key, (_, aliases) in TESTS.items() for alias in aliases}


def normalize_name(name: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", name.lower())).strip()


def canonical_key(name: str) -> str:
    """Stable key used to match the same test across reports."""
    norm = normalize_name(name)
    return _ALIAS_TO_KEY.get(norm, norm)


def is_known_test(name: str) -> bool:
    return normalize_name(name) in _ALIAS_TO_KEY


def display_name(name: str) -> str:
    key = canonical_key(name)
    if key in TESTS:
        return TESTS[key][0]
    return re.sub(r"\s+", " ", name).strip()
