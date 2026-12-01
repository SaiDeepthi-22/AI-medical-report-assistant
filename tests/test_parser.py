from pathlib import Path

import pdfplumber
import pytest

from core.parser import classify, extract_report_date, parse_line, parse_report

SAMPLES = Path(__file__).resolve().parent.parent / "samples"


def pdf_text(name):
    with pdfplumber.open(SAMPLES / name) as pdf:
        return "\n".join(p.extract_text() or "" for p in pdf.pages)


def by_name(params):
    return {p["name"]: p for p in params}


def test_lipid_pdf_uses_report_ranges():
    params, _ = parse_report(pdf_text("Report-1 Lipid_Profile_Report.pdf"))
    p = by_name(params)
    assert p["Total Cholesterol"]["value"] == 240 and p["Total Cholesterol"]["status"] == "High"
    assert p["Total Cholesterol"]["range_source"] == "report"
    assert p["HDL"]["status"] == "Low" and p["HDL"]["ref_low"] == 40
    assert p["LDL"]["ref_high"] == 100


def test_clinical_pdf_extracts_units_ranges_and_tsh():
    params, warnings = parse_report(pdf_text("Report-2 Normal_Clinical_Report.pdf"))
    p = by_name(params)
    assert len(params) == 7 and warnings == []
    assert p["TSH"]["unit"] == "µIU/mL" and p["TSH"]["ref_low"] == 0.4
    assert p["RBC"]["unit"] == "million /mcL"
    assert p["Platelets"]["ref_high"] == 450000
    assert all(x["status"] == "Normal" for x in params)


def test_text_report_without_ranges_uses_labelled_defaults():
    params, warnings = parse_report((SAMPLES / "Report-3 Text Report.txt").read_text())
    assert len(params) == 13
    assert all(p["range_source"] == "default" for p in params)
    assert by_name(params)["Hemoglobin"]["status"] == "Low"
    assert any("default" in w for w in warnings)


def test_report_dates():
    assert extract_report_date(pdf_text("Report-2 Normal_Clinical_Report.pdf")) == "2026-03-07"
    assert extract_report_date("Report Date: 12 Aug 2025\nDOB: 01/01/1990") == "2025-08-12"
    assert extract_report_date("no date here") is None


@pytest.mark.parametrize("line", [
    "Patient Name Demo Patient", "Age 28", "Report Date 07 Mar 2026", "Phone: 9876543210",
    "Clinical Observation: all values 3 normal", "Increased cardiovascular risk 2 times",
    "Page 1 of 2", "CRP <0.5 mg/L",
])
def test_non_result_lines_are_ignored(line):
    assert parse_line(line) is None


def test_never_invents_values():
    params, _ = parse_report("Hemoglobin: pending\nSodium - not tested\nHello world 12")
    assert params == []


def test_duplicate_conflicting_values_warn_and_keep_first():
    params, warnings = parse_report("Glucose 90 mg/dL 70 - 100\nGlucose 130 mg/dL 70 - 100")
    assert len(params) == 1 and params[0]["value"] == 90
    assert any("more than once" in w for w in warnings)


def test_range_styles_and_strictness():
    assert classify(200, None, 200, False, True) == "High"      # "<200" and value 200
    assert classify(200, None, 200, False, False) == "Normal"   # "<=200"
    assert classify(40, 40, None, True, False) == "Low"         # ">40" and value 40
    assert classify(5, None, None) == "No range"
    p = parse_line("Vitamin B12 450 pg/mL 200 - 900")
    assert p["name"] == "Vitamin B12" and p["ref_high"] == 900 and p["status"] == "Normal"
    p = parse_line("1. Hemoglobin (g/dL) 13,5 12.0 - 15.5")
    assert p is None or p["unit"] == "g/dL"
