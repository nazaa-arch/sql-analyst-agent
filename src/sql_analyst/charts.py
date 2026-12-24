"""Automatic Chart.js v4 specification generator from SQL execution results."""

from __future__ import annotations

from typing import Any

from sql_analyst.schemas import ChartDataset, ChartSpec, ChartType, SQLExecutionResult

# Accessible, high-contrast color palette for dark & light Chart.js v4 themes
CHART_PALETTE: list[tuple[str, str]] = [
    ("rgba(59, 130, 246, 0.80)", "#3b82f6"),   # Blue
    ("rgba(16, 185, 129, 0.80)", "#10b981"),   # Emerald
    ("rgba(245, 158, 11, 0.80)", "#f59e0b"),   # Amber
    ("rgba(139, 92, 246, 0.80)", "#8b5cf6"),   # Violet
    ("rgba(239, 68, 68, 0.80)", "#ef4444"),    # Red
    ("rgba(6, 182, 212, 0.80)", "#06b6d4"),    # Cyan
    ("rgba(236, 72, 153, 0.80)", "#ec4899"),   # Pink
    ("rgba(132, 204, 22, 0.80)", "#84cc16"),   # Lime
]

TIME_COLUMN_NAMES: frozenset[str] = frozenset(
    {"perf_date", "order_date", "date", "day", "month", "quarter", "week", "year"}
)

METRIC_PRIORITY: list[str] = [
    "roas",
    "mom_growth_pct",
    "qoq_growth_pct",
    "growth_pct",
    "total_revenue",
    "attributed_revenue",
    "gross_profit",
    "total_spent",
    "net_revenue",
    "ad_spend",
    "delay_rate_pct",
    "profit_margin_pct",
    "cancellation_rate_pct",
    "return_rate_pct",
    "ctr_pct",
    "cpa",
    "avg_delivery_days",
    "total_discount",
    "total_units_sold",
    "units_sold",
    "attributed_orders",
    "order_count",
    "total_orders",
    "stock_qty",
    "avg_shipping_cost",
    "total_amount",
]


def humanize_col(col: str) -> str:
    """Convert a SQL snake_case identifier into a readable Chart.js label."""
    low = col.lower()
    if low == "roas":
        return "ROAS"
    if low == "ctr_pct":
        return "CTR (%)"
    if low == "cpa":
        return "CPA"
    if low == "aov":
        return "AOV"
    if low == "mom_growth_pct":
        return "MoM Growth (%)"
    if low == "qoq_growth_pct":
        return "QoQ Growth (%)"
    return col.replace("_", " ").title().replace("Pct", "(%)").replace("Avg ", "Avg. ")


def choose_primary_metric_col(columns: list[str], rows: list[dict[str, Any]]) -> str | None:
    """Select the most meaningful numeric metric column from SQL output rows."""
    if not rows:
        return None
    numeric_cols: list[str] = []
    for col in columns:
        low = col.lower()
        if low.endswith("_id") or low == "id":
            continue
        sample_vals = [r.get(col) for r in rows if r.get(col) is not None]
        if sample_vals and all(
            isinstance(v, int | float) and not isinstance(v, bool) for v in sample_vals
        ):
            numeric_cols.append(col)
    if not numeric_cols:
        return None

    for preferred in METRIC_PRIORITY:
        if preferred in numeric_cols:
            return preferred
    return numeric_cols[-1]


def _detect_multi_series_pivot(
    columns: list[str],
    rows: list[dict[str, Any]],
) -> tuple[str, str] | None:
    """Detect (x_col, series_col) when rows represent a long-format multi-series table.

    Example: (perf_date, brand_name, roas) where each perf_date appears once per brand_name.
    """
    str_cols: list[str] = []
    for col in columns:
        sample = next((r.get(col) for r in rows if r.get(col) is not None), None)
        if isinstance(sample, str):
            str_cols.append(col)
    if len(str_cols) < 2:
        return None

    x_col = next((c for c in str_cols if c.lower() in TIME_COLUMN_NAMES), str_cols[0])
    series_candidates = [c for c in str_cols if c != x_col]
    for series_col in series_candidates:
        x_vals = [str(r.get(x_col, "")) for r in rows]
        series_vals = [str(r.get(series_col, "")) for r in rows]
        unique_x = len(set(x_vals))
        unique_series = len(set(series_vals))
        # Pivot only when multiple series share x-axis points cleanly (2..10 series, >=2 x points)
        if 2 <= unique_series <= 10 and unique_x >= 2 and len(rows) > unique_x:
            return x_col, series_col
    return None


def _build_chartjs_v4_config(
    chart_type: ChartType,
    title: str,
    x_label: str | None,
    y_label: str | None,
    labels: list[str],
    datasets: list[ChartDataset],
) -> dict[str, Any] | None:
    """Construct a complete, spec-compliant Chart.js v4 JSON configuration object."""
    if chart_type == "table" or not labels or not datasets:
        return None

    chartjs_datasets: list[dict[str, Any]] = []
    for idx, ds in enumerate(datasets):
        bg_color, border_color = CHART_PALETTE[idx % len(CHART_PALETTE)]
        if chart_type == "doughnut":
            slice_bgs = [CHART_PALETTE[i % len(CHART_PALETTE)][0] for i in range(len(labels))]
            slice_borders = [CHART_PALETTE[i % len(CHART_PALETTE)][1] for i in range(len(labels))]
            chartjs_datasets.append(
                {
                    "label": ds.label,
                    "data": ds.data,
                    "backgroundColor": slice_bgs,
                    "borderColor": slice_borders,
                    "borderWidth": 2,
                }
            )
        elif chart_type == "line":
            chartjs_datasets.append(
                {
                    "label": ds.label,
                    "data": ds.data,
                    "borderColor": border_color,
                    "backgroundColor": bg_color,
                    "borderWidth": 2,
                    "tension": 0.3,
                    "fill": len(datasets) == 1,
                    "pointRadius": 3,
                }
            )
        else:
            chartjs_datasets.append(
                {
                    "label": ds.label,
                    "data": ds.data,
                    "backgroundColor": bg_color,
                    "borderColor": border_color,
                    "borderWidth": 1,
                    "borderRadius": 4,
                }
            )

    options: dict[str, Any] = {
        "responsive": True,
        "maintainAspectRatio": False,
        "plugins": {
            "legend": {
                "display": len(datasets) > 1 or chart_type == "doughnut",
                "position": "top",
            },
            "title": {
                "display": True,
                "text": title,
            },
        },
    }

    # Chart.js v4: doughnut charts do not use cartesian x/y scales
    if chart_type in ("bar", "line"):
        options["scales"] = {
            "x": {
                "title": {"display": bool(x_label), "text": x_label or ""},
            },
            "y": {
                "beginAtZero": True,
                "title": {"display": bool(y_label), "text": y_label or ""},
            },
        }

    return {
        "type": chart_type,
        "data": {
            "labels": labels,
            "datasets": chartjs_datasets,
        },
        "options": options,
    }


def build_chart_spec(
    question: str,
    plan_chart_type: ChartType,
    result: SQLExecutionResult,
) -> ChartSpec:
    """Build a ChartSpec with an embedded ready-to-render Chart.js v4 JSON config."""
    if result.row_count <= 1 or not result.columns:
        return ChartSpec(
            chart_type="table",
            title=question[:80],
            labels=[],
            datasets=[],
            chartjs_config=None,
        )

    metric_col = choose_primary_metric_col(result.columns, result.rows)
    if metric_col is None:
        return ChartSpec(
            chart_type="table",
            title=question[:80],
            labels=[],
            datasets=[],
            chartjs_config=None,
        )

    # Check for long-format multi-series pivot (e.g., daily ROAS across multiple brands)
    pivot = _detect_multi_series_pivot(result.columns, result.rows)
    if pivot is not None:
        x_col, series_col = pivot
        ordered_x: list[str] = list(dict.fromkeys(str(r.get(x_col, "")) for r in result.rows))
        ordered_series: list[str] = list(
            dict.fromkeys(str(r.get(series_col, "")) for r in result.rows)
        )
        lookup: dict[tuple[str, str], float] = {}
        for row in result.rows:
            val = row.get(metric_col)
            if isinstance(val, int | float) and not isinstance(val, bool):
                lookup[(str(row.get(x_col, "")), str(row.get(series_col, "")))] = float(val)

        chart_type: ChartType = "line" if x_col.lower() in TIME_COLUMN_NAMES else "bar"
        datasets = [
            ChartDataset(
                label=series_name,
                data=[lookup.get((x_val, series_name)) for x_val in ordered_x],
            )
            for series_name in ordered_series
        ]
        title = f"{humanize_col(metric_col)} by {humanize_col(x_col)} & {humanize_col(series_col)}"
        x_label = humanize_col(x_col)
        y_label = humanize_col(metric_col)
        cfg = _build_chartjs_v4_config(chart_type, title, x_label, y_label, ordered_x, datasets)
        return ChartSpec(
            chart_type=chart_type,
            title=title,
            x_label=x_label,
            y_label=y_label,
            labels=ordered_x,
            datasets=datasets,
            chartjs_config=cfg,
        )

    # Identify single-series label column (first non-numeric column)
    label_col: str | None = None
    for col in result.columns:
        sample = next((r.get(col) for r in result.rows if r.get(col) is not None), None)
        if isinstance(sample, str):
            label_col = col
            break
    if label_col is None:
        label_col = result.columns[0]

    # Auto-refine chart type for clarity
    chart_type = plan_chart_type
    if label_col.lower() in TIME_COLUMN_NAMES:
        chart_type = "line"
    elif (chart_type == "doughnut" and result.row_count > 8) or (
        chart_type == "table" and result.row_count >= 2
    ):
        chart_type = "bar"

    labels = [str(r.get(label_col, "")) for r in result.rows]
    values: list[float | None] = [
        float(r[metric_col]) if isinstance(r.get(metric_col), int | float) else None
        for r in result.rows
    ]
    datasets = [ChartDataset(label=humanize_col(metric_col), data=values)]

    # Pair revenue & gross_profit on grouped bar charts (identical currency unit)
    if chart_type == "bar" and metric_col == "gross_profit" and "total_revenue" in result.columns:
        rev_values: list[float | None] = [
            float(r["total_revenue"]) if isinstance(r.get("total_revenue"), int | float) else None
            for r in result.rows
        ]
        datasets = [
            ChartDataset(label="Total Revenue", data=rev_values),
            ChartDataset(label="Gross Profit", data=values),
        ]

    title = f"{humanize_col(metric_col)} by {humanize_col(label_col)}"
    x_label = humanize_col(label_col)
    y_label = humanize_col(metric_col)
    cfg = _build_chartjs_v4_config(chart_type, title, x_label, y_label, labels, datasets)

    return ChartSpec(
        chart_type=chart_type,
        title=title,
        x_label=x_label,
        y_label=y_label,
        labels=labels,
        datasets=datasets,
        chartjs_config=cfg,
    )
