"""Tests for multi-brand ROAS analytics, period-over-period growth, Chart.js v4 specs, and gateway support."""

from __future__ import annotations

from typing import Any

import httpx
import pytest

from sql_analyst.agent import SQLAnalystAgent
from sql_analyst.charts import build_chart_spec
from sql_analyst.config import Settings
from sql_analyst.planner import OpenAISQLPlanner
from sql_analyst.schemas import SQLExecutionResult


@pytest.mark.asyncio
async def test_multi_brand_roas_14_day_comparison_leaderboard(agent: SQLAnalystAgent) -> None:
    resp = await agent.ask("Compare ROAS across brands over the last 14 days")
    assert resp.status == "completed"
    assert resp.execution is not None
    assert resp.execution.row_count == 5
    assert "roas" in resp.execution.columns
    assert "brand_name" in resp.execution.columns
    assert "-13 days" in resp.sql
    assert resp.grounding is not None
    assert resp.grounding.is_grounded is True

    assert resp.chart is not None
    assert resp.chart.chart_type == "bar"
    cfg = resp.chart.chartjs_config
    assert cfg is not None
    assert cfg["type"] == "bar"
    assert len(cfg["data"]["labels"]) == 5
    assert len(cfg["data"]["datasets"]) == 1
    assert cfg["options"]["scales"]["y"]["beginAtZero"] is True


@pytest.mark.asyncio
async def test_daily_multi_brand_roas_14_day_multi_series_chart(agent: SQLAnalystAgent) -> None:
    resp = await agent.ask("Bandingkan tren ROAS harian antar brand 14 hari terakhir")
    assert resp.status == "completed"
    assert resp.language == "id"
    assert resp.execution is not None
    assert resp.execution.row_count == 70  # 14 days * 5 brands
    assert resp.grounding is not None
    assert resp.grounding.is_grounded is True

    assert resp.chart is not None
    assert resp.chart.chart_type == "line"
    assert len(resp.chart.labels) == 14
    assert len(resp.chart.datasets) == 5

    cfg = resp.chart.chartjs_config
    assert cfg is not None
    assert cfg["type"] == "line"
    assert len(cfg["data"]["datasets"]) == 5
    for ds in cfg["data"]["datasets"]:
        assert len(ds["data"]) == 14
        assert "borderColor" in ds
        assert ds["tension"] == 0.3
    assert cfg["options"]["plugins"]["legend"]["display"] is True


@pytest.mark.asyncio
async def test_channel_roas_and_period_over_period_growth(agent: SQLAnalystAgent) -> None:
    ch_resp = await agent.ask("Compare ROAS and CPA by marketing channel over the last 30 days")
    assert ch_resp.status == "completed"
    assert ch_resp.execution is not None
    assert ch_resp.execution.row_count == 4
    assert "cpa" in ch_resp.execution.columns
    assert ch_resp.grounding is not None and ch_resp.grounding.is_grounded is True

    mom_resp = await agent.ask("Show month-over-month revenue growth in 2025")
    assert mom_resp.status == "completed"
    assert "LAG(" in mom_resp.sql
    assert mom_resp.execution is not None
    assert mom_resp.execution.row_count == 12
    assert "mom_growth_pct" in mom_resp.execution.columns
    assert mom_resp.chart is not None
    assert mom_resp.chart.chart_type == "line"
    assert mom_resp.grounding is not None and mom_resp.grounding.is_grounded is True


def test_chartjs_v4_doughnut_spec_omits_cartesian_scales() -> None:
    result = SQLExecutionResult(
        columns=["status", "order_count"],
        rows=[
            {"status": "completed", "order_count": 400},
            {"status": "shipped", "order_count": 70},
            {"status": "cancelled", "order_count": 95},
            {"status": "returned", "order_count": 35},
        ],
        row_count=4,
    )
    spec = build_chart_spec("Order status breakdown", "doughnut", result)
    assert spec.chart_type == "doughnut"
    cfg = spec.chartjs_config
    assert cfg is not None
    assert cfg["type"] == "doughnut"
    assert "scales" not in cfg["options"]
    assert len(cfg["data"]["datasets"][0]["backgroundColor"]) == 4


@pytest.mark.asyncio
async def test_openai_compatible_gateway_works_without_api_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, Any] = {}

    class _MockClient:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            del args, kwargs

        async def __aenter__(self) -> _MockClient:
            return self

        async def __aexit__(self, *args: Any) -> None:
            del args

        async def post(
            self,
            url: str,
            json: dict[str, Any] | None = None,
            headers: dict[str, str] | None = None,
        ) -> httpx.Response:
            captured["url"] = url
            captured["headers"] = headers or {}
            req = httpx.Request("POST", url)
            return httpx.Response(
                200,
                json={
                    "choices": [
                        {
                            "message": {
                                "content": '{"sql": "SELECT brand_name FROM brands", "reasoning": "ok", "chart_type": "table"}'
                            }
                        }
                    ]
                },
                request=req,
            )

    monkeypatch.setattr(httpx, "AsyncClient", _MockClient)

    cfg = Settings(
        provider="openai",
        model="sentinel-default",
        openai_base_url="http://localhost:8080/v1",
        openai_api_key=None,
    )
    plan = await OpenAISQLPlanner(cfg).plan("List brands", "-- ddl", [])
    assert plan.sql == "SELECT brand_name FROM brands"
    assert captured["url"] == "http://localhost:8080/v1/chat/completions"
    assert "Authorization" not in captured["headers"]
