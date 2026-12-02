"""Report analysis pipeline: parse -> classify -> explain (LLM if available, template otherwise)."""
from __future__ import annotations

import pandas as pd

from . import llm
from .glossary import describe
from .parser import extract_report_date, format_range, parse_report
from .prompts import DISCLAIMER, SUMMARY_INSTRUCTIONS, SYSTEM_RULES, mask_pii

RANGE_SOURCE_LABEL = {"report": "report", "default": "default (not from report)", "none": "-"}


def analyze_text(text: str) -> dict:
    params, warnings = parse_report(text)
    return {"parameters": params, "warnings": warnings, "report_date": extract_report_date(text)}


def range_text(p: dict) -> str:
    return format_range(p.get("ref_low"), p.get("ref_high"),
                        bool(p.get("low_strict")), bool(p.get("high_strict")))


def value_text(p: dict) -> str:
    return f"{p['value']:g} {p.get('unit') or ''}".strip()


def params_to_df(params: list[dict]) -> pd.DataFrame:
    rows = [{
        "Parameter": p["name"],
        "Value": f"{p['value']:g}",
        "Unit": p.get("unit") or "",
        "Reference range": range_text(p) if p.get("range_source") != "none" else "not available",
        "Range source": RANGE_SOURCE_LABEL.get(p.get("range_source"), "-"),
        "Status": p["status"],
        "Printed flag": p.get("reported_flag") or "",
    } for p in params]
    return pd.DataFrame(rows, columns=["Parameter", "Value", "Unit", "Reference range",
                                       "Range source", "Status", "Printed flag"])


def out_of_range(params: list[dict]) -> list[dict]:
    return [p for p in params if p["status"] in ("Low", "High")]


def params_context(params: list[dict]) -> str:
    lines = []
    for p in params:
        lines.append(
            f"- {p['name']}: {value_text(p)} | reference range: "
            f"{range_text(p) if p.get('range_source') != 'none' else 'not available'} "
            f"({RANGE_SOURCE_LABEL.get(p.get('range_source'), '-')}) | status: {p['status']}"
        )
    return "\n".join(lines)


def build_template_summary(params: list[dict]) -> str:
    """Deterministic explanation used when no AI model is configured or the model fails."""
    out = out_of_range(params)
    parts = [
        "### Overview",
        f"{len(params)} test value(s) were read from this report. "
        f"{len(out)} of them fall outside the reference range used "
        "(the report's own range where printed).",
        "",
        "### Values outside the reference range",
    ]
    if not out:
        parts.append("No values were found outside the reference ranges that could be compared.")
    for p in out:
        what = describe(p["key"])
        line = (f"- **{p['name']}**: {value_text(p)} - **{p['status']}** "
                f"(reference {range_text(p)}, {RANGE_SOURCE_LABEL[p['range_source']]}).")
        if what:
            line += f" General information: {what}"
        parts.append(line)
    parts += ["", "### Next step",
              "A result outside a reference range is not a diagnosis. Please discuss these "
              "results with a qualified healthcare professional."]
    return "\n".join(parts)


def generate_summary(params: list[dict], raw_text: str) -> tuple[str, str]:
    """Return (markdown, source). source is 'provider:model' or 'offline-template[...]'."""
    if not llm.is_available():
        return build_template_summary(params), "offline-template"
    user_msg = (
        f"REPORT CONTEXT\nExtracted values:\n{params_context(params)}\n\n"
        f"Report text (identifiers hidden):\n{mask_pii(raw_text)[:6000]}\n\n{SUMMARY_INSTRUCTIONS}"
    )
    try:
        text, label = llm.complete_with_model(SYSTEM_RULES, [{"role": "user", "content": user_msg}])
        return text, label
    except llm.LLMError as exc:
        return (build_template_summary(params) +
                f"\n\n_AI model unavailable ({exc}). Showing the offline summary instead._",
                "offline-template (AI error)")


__all__ = ["analyze_text", "params_to_df", "generate_summary", "build_template_summary",
           "out_of_range", "range_text", "value_text", "params_context", "DISCLAIMER"]
