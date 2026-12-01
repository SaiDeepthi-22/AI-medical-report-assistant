"""Matplotlib figures used by the dashboard, analysis and comparison pages."""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

COLORS = {"Low": "#E8A33D", "Normal": "#2E9E83", "High": "#D64545", "No range": "#9AA7AD"}


def status_counts_fig(params: list[dict]):
    order = ["Low", "Normal", "High", "No range"]
    counts = [sum(1 for p in params if p["status"] == s) for s in order]
    fig, ax = plt.subplots(figsize=(4.2, 2.8))
    bars = ax.bar(order, counts, color=[COLORS[s] for s in order])
    ax.bar_label(bars)
    ax.set_ylabel("Number of tests")
    ax.set_title("Results by status")
    ax.spines[["top", "right"]].set_visible(False)
    ax.set_ylim(0, max(counts + [1]) * 1.2)
    fig.tight_layout()
    return fig


def range_position_fig(params: list[dict]):
    """Where each value sits inside its reference range (0 = lower limit, 1 = upper limit)."""
    rows = [p for p in params if p.get("ref_low") is not None and p.get("ref_high") is not None]
    if not rows:
        return None
    fig, ax = plt.subplots(figsize=(6.5, 0.45 * len(rows) + 1.2))
    for i, p in enumerate(rows):
        pos = (p["value"] - p["ref_low"]) / (p["ref_high"] - p["ref_low"])
        shown = max(-0.35, min(1.35, pos))
        ax.barh(i, 1, color="#DDEEF0", height=0.5)
        ax.plot(shown, i, "o", color=COLORS[p["status"]], markersize=9)
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([p["name"] for p in rows])
    ax.invert_yaxis()
    ax.set_xlim(-0.4, 1.4)
    ax.set_xticks([0, 1])
    ax.set_xticklabels(["lower limit", "upper limit"])
    ax.axvline(0, color="#7A8C92", lw=0.8)
    ax.axvline(1, color="#7A8C92", lw=0.8)
    ax.set_title("Position of each value within its reference range")
    ax.spines[["top", "right", "left"]].set_visible(False)
    fig.tight_layout()
    return fig


def abnormal_per_report_fig(reports: list[dict]):
    rows = list(reversed(reports))  # oldest first
    labels = [(r["report_date"] or r["uploaded_at"][:10]) for r in rows]
    fig, ax = plt.subplots(figsize=(6, 2.8))
    bars = ax.bar(range(len(rows)), [r["n_abnormal"] for r in rows], color="#0E7C86")
    ax.bar_label(bars)
    ax.set_xticks(range(len(rows)))
    ax.set_xticklabels(labels, rotation=30, ha="right", fontsize=8)
    ax.set_ylabel("Low/High values")
    ax.set_title("Values outside range, per report")
    ax.spines[["top", "right"]].set_visible(False)
    ax.set_ylim(0, max([r["n_abnormal"] for r in rows] + [1]) * 1.25)
    fig.tight_layout()
    return fig


def trend_fig(points: list[dict], name: str, unit: str):
    """points: dicts with sort_date, value, ref_low, ref_high (oldest first)."""
    fig, ax = plt.subplots(figsize=(6, 3))
    xs = list(range(len(points)))
    ax.plot(xs, [p["value"] for p in points], "-o", color="#0E7C86")
    last = points[-1]
    if last.get("ref_low") is not None and last.get("ref_high") is not None:
        ax.axhspan(last["ref_low"], last["ref_high"], color="#DDEEF0", alpha=0.7,
                   label="reference range (latest report)")
        ax.legend(fontsize=8, loc="best")
    ax.set_xticks(xs)
    ax.set_xticklabels([p["sort_date"] for p in points], rotation=30, ha="right", fontsize=8)
    ax.set_ylabel(unit or "value")
    ax.set_title(f"{name} over time")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    return fig


def pct_change_fig(rows: list[dict]):
    rows = [r for r in rows if r["change_pct"] is not None]
    if not rows:
        return None
    fig, ax = plt.subplots(figsize=(6.5, 0.4 * len(rows) + 1.2))
    ax.barh([r["name"] for r in rows], [r["change_pct"] for r in rows], color="#4B8FA3")
    ax.invert_yaxis()
    ax.axvline(0, color="#7A8C92", lw=0.8)
    ax.set_xlabel("Change from Report A to Report B (%)")
    ax.set_title("Percentage change per parameter")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    return fig
