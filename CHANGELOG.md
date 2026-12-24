# Changelog

All notable changes to **sql-analyst-agent** are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [2.0.0] - 2026-12-24

### Added
- **Automatic SQL `LIMIT` Capping (`enforce_sql_limit`) & Schema Table Grounding (`unknown_tables`)**: Paren-depth and quote-aware SQL limiter automatically appends or caps top-level `LIMIT` clauses to `max_rows + 1` (leaving nested CTE/subquery limits untouched), and `validate_sql(..., known_tables=...)` flags hallucinated table references while ignoring CTE aliases.
- **Schema Distinct Value Introspection**: `get_schema_info()` now introspects sorted distinct values (`sample_values`) for low-cardinality categorical columns and embeds them into `get_schema_context()` to ground NL-to-SQL prompts.
- **Synthetic Multi-Brand ROAS Demo Dataset**: Added `brands` (5 synthetic brands: `NovaTech`, `LoomWear`, `HomeCraft`, `PureHarvest`, `VitalPeak`) and `ad_performance` (1,200 daily rows across 60 days × 5 brands × 4 channels: `Meta Ads`, `Google Ads`, `TikTok Ads`, `Marketplace Ads`) using an independent deterministic RNG stream.
- **Expert Offline BI Intents**: Added deterministic bilingual (EN & ID) SQL planning for multi-brand ROAS comparison, daily multi-brand ROAS trends over rolling N-day windows (e.g. last 14 days), marketing channel ROAS/CTR/CPA comparison, period-over-period growth (MoM & QoQ via SQLite `LAG()`), and time-windowed daily order/revenue trends.
- **Chart.js v4 Auto-Spec Generator (`src/sql_analyst/charts.py`)**: Automatically generates ready-to-render Chart.js v4 JSON configs (`bar`, `line`, `doughnut`, and automatic long-to-wide multi-series pivoting for multi-brand daily ROAS line/grouped comparisons).
- **Zero-Hallucination Numeric Grounding Verifier (`src/sql_analyst/verifier.py`)**: Verifies every numeric claim in executive summaries and KPI cards against actual SQL output rows and rollups, returning a structured `GroundingReport` (`is_grounded`, `checked_claims`, `verified_claims`, `ungrounded_claims`).
- **Streamlined Production Endpoint (`POST /v1/query`)**: Returns SQL, rows, columns, `execution_ms`, ready-to-render `chartjs_config`, grounded summary, KPIs, and `GroundingReport`.
- **CLI (`sql-analyst`)**: Added `sql-analyst query`, `schema`, `validate`, `seed`, and `serve` subcommands with `--json` and `--chart-out` support.
- **OpenAI-Compatible Gateway Support**: `OpenAISQLPlanner` now supports custom OpenAI-compatible gateways (e.g. `sentinel-llm-gateway`, vLLM, LiteLLM, Ollama `/v1`) with optional API keys for non-OpenAI base URLs.

### Fixed
- Resolved Ruff `UP038` union-type `isinstance` lint warnings across `agent.py` and `eval/run_eval.py`.

## [1.0.0] - 2026-04-01

### Added
- Initial release with strict read-only SQLite security sandbox (`mode=ro`, `PRAGMA query_only = ON`, `set_authorizer`, `set_progress_handler`), multi-step self-correction loop, bilingual local planner + Ollama/Gemini/OpenAI adapters, FastAPI + SQL Analyst Studio UI, and 30-task ground-truth evaluation harness.
