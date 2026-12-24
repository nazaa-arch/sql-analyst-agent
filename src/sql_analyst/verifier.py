"""Zero-hallucination numeric grounding verifier for SQL analytics reports."""

from __future__ import annotations

import contextlib
import math
import re
from typing import Any

from sql_analyst.schemas import GroundingReport, KPIHighlight, SQLExecutionResult

# Matches dates (2026-06-30, 2025-01, 2025-Q1) so we don't misread date segments as standalone metrics
_DATE_OR_QUARTER_RE = re.compile(r"\b\d{4}(?:-\d{2}(?:-\d{2})?|-Q[1-4])\b", re.IGNORECASE)
# Matches formatted numbers: 1,234,567.89, 4.65x, 12.34%, -5.20%, 500
_NUMBER_TOKEN_RE = re.compile(r"(?<![A-Za-z0-9_])(-?\d{1,3}(?:,\d{3})*(?:\.\d+)?|-?\d+(?:\.\d+)?)(%|x)?\b")


def _extract_allowed_numbers(result: SQLExecutionResult) -> set[float]:
    """Collect every numeric value grounded directly in the SQL result set and its basic rollups."""
    allowed: set[float] = {float(result.row_count)}

    numeric_by_col: dict[str, list[float]] = {}
    for row in result.rows:
        for col, val in row.items():
            if isinstance(val, bool):
                allowed.add(float(int(val)))
            elif isinstance(val, int | float) and math.isfinite(float(val)):
                fval = float(val)
                allowed.add(fval)
                allowed.add(round(fval))
                allowed.add(round(fval, 2))
                numeric_by_col.setdefault(col, []).append(fval)
            elif isinstance(val, str):
                # Numbers embedded inside string labels (e.g., "27-Inch IPS Monitor", "750ml", "30s")
                for m in _NUMBER_TOKEN_RE.finditer(_DATE_OR_QUARTER_RE.sub(" ", val)):
                    with contextlib.suppress(ValueError):
                        allowed.add(float(m.group(1).replace(",", "")))

    # Add grounded column-level rollups (sum, avg, min, max, distinct count)
    for col, vals in numeric_by_col.items():
        del col
        if not vals:
            continue
        col_sum = sum(vals)
        col_avg = col_sum / len(vals)
        for derived in (col_sum, col_avg, min(vals), max(vals), float(len(vals))):
            allowed.add(derived)
            allowed.add(round(derived))
            allowed.add(round(derived, 2))

    # Distinct counts of string columns (e.g. number of unique dates or brands in a multi-series result)
    for col in result.columns:
        distinct_str = {str(r.get(col)) for r in result.rows if r.get(col) is not None}
        if distinct_str:
            allowed.add(float(len(distinct_str)))

    return allowed


def _is_value_grounded(claimed: float, allowed: set[float], rel_tol: float = 1e-3, abs_tol: float = 0.51) -> bool:
    """Return True if claimed number matches any SQL-grounded number within rounding tolerance."""
    for ref in allowed:
        if math.isclose(claimed, ref, rel_tol=rel_tol, abs_tol=0.015):
            return True
        # Allow whole-number currency rounding (e.g. Rp 1,234,567 vs 1234567.42)
        if claimed == float(int(claimed)) and abs(claimed - ref) <= abs_tol:
            return True
    return False


def verify_numeric_grounding(
    summary: str,
    kpis: list[KPIHighlight],
    result: SQLExecutionResult,
) -> GroundingReport:
    """Verify that every numeric claim in the summary and KPI cards matches actual SQL output."""
    allowed = _extract_allowed_numbers(result)

    # Also allow literal text strings present in SQL rows (dates, quarters, product codes)
    texts_to_check: list[str] = [summary] + [k.value for k in kpis]
    checked = 0
    verified = 0
    ungrounded: list[str] = []
    verified_values: list[str] = []

    for text in texts_to_check:
        # Strip ISO dates / quarters before scanning numeric metrics
        scrubbed = _DATE_OR_QUARTER_RE.sub(" ", text)
        for match in _NUMBER_TOKEN_RE.finditer(scrubbed):
            raw_token = match.group(0)
            num_str = match.group(1).replace(",", "")
            try:
                num_val = float(num_str)
            except ValueError:
                continue
            checked += 1
            if _is_value_grounded(num_val, allowed):
                verified += 1
                verified_values.append(raw_token)
            else:
                ungrounded.append(raw_token)

    return GroundingReport(
        is_grounded=len(ungrounded) == 0,
        checked_claims=checked,
        verified_claims=verified,
        ungrounded_claims=ungrounded,
        verified_values=verified_values,
    )


def extract_numeric_cells(rows: list[dict[str, Any]]) -> list[float]:
    """Utility helper returning all finite numeric cell values from SQL rows."""
    out: list[float] = []
    for row in rows:
        for val in row.values():
            if isinstance(val, int | float) and not isinstance(val, bool) and math.isfinite(float(val)):
                out.append(float(val))
    return out
