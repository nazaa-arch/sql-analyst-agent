"""Tests for the zero-hallucination numeric grounding verifier."""

from __future__ import annotations

from sql_analyst.schemas import KPIHighlight, SQLExecutionResult
from sql_analyst.verifier import verify_numeric_grounding


def _sample_roas_result() -> SQLExecutionResult:
    return SQLExecutionResult(
        columns=["brand_name", "ad_spend", "attributed_revenue", "roas"],
        rows=[
            {"brand_name": "PureHarvest", "ad_spend": 10000000.0, "attributed_revenue": 51200000.0, "roas": 5.12},
            {"brand_name": "NovaTech", "ad_spend": 20000000.0, "attributed_revenue": 93000000.0, "roas": 4.65},
            {"brand_name": "LoomWear", "ad_spend": 15000000.0, "attributed_revenue": 57750000.0, "roas": 3.85},
        ],
        row_count=3,
    )


def test_verifier_accepts_grounded_metrics_and_rollups() -> None:
    result = _sample_roas_result()
    summary = (
        "Query returned 3 rows for 2026-06-17 to 2026-06-30. "
        "PureHarvest leads with ROAS of 5.12x on Rp 10,000,000 spend."
    )
    kpis = [
        KPIHighlight(label="Rows Returned", value="3"),
        KPIHighlight(label="Lead ROAS", value="5.12x"),
        KPIHighlight(label="Avg. ROAS", value="4.54x"),
    ]
    report = verify_numeric_grounding(summary, kpis, result)
    assert report.is_grounded is True
    assert report.checked_claims >= 5
    assert report.verified_claims == report.checked_claims
    assert report.ungrounded_claims == []


def test_verifier_catches_hallucinated_numbers() -> None:
    result = _sample_roas_result()
    hallucinated_summary = (
        "PureHarvest achieved an extraordinary 9.99x ROAS with Rp 888,777,666 in revenue."
    )
    kpis = [KPIHighlight(label="Lead ROAS", value="9.99x")]

    report = verify_numeric_grounding(hallucinated_summary, kpis, result)
    assert report.is_grounded is False
    assert "9.99x" in report.ungrounded_claims
    assert "888,777,666" in report.ungrounded_claims
