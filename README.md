# SQL Analyst Agent

**Zero-hallucination, read-only SQL Analyst Agent** with a strict SQLite security sandbox, schema distinct-value grounding, multi-step SQL self-repair loop, automatic **Chart.js v4** visualization specs (including multi-series pivoting), a **Zero-Hallucination Numeric Grounding Verifier**, FastAPI REST API + CLI (`sql-analyst`), dark-mode **SQL Analyst Studio UI**, and a **30-task ground-truth Evaluation Harness**.

Runs **100% offline out-of-the-box** using a deterministic bilingual (Indonesian & English) analytical SQL planner (including multi-brand ROAS comparisons, rolling 14-day trends, period-over-period MoM/QoQ growth, top-N rankings, and logistics KPIs), and plugs seamlessly into any **OpenAI-compatible gateway** (e.g., `sentinel-llm-gateway`, OpenAI, vLLM, LiteLLM), **Google Gemini**, or **Ollama**.

---

## Architecture

```mermaid
flowchart TD
    U["User / REST API Client (ID & EN)"] --> API["FastAPI Server & Dark-Mode Studio UI"]
    API --> S1["1. inspect_schema: Introspect DDL, FKs & Sample Values"]
    S1 --> S2["2. generate_sql: Multi-Provider Planner (local / ollama / gemini / openai)"]
    S2 --> S3["3. validate_sql: Static Read-Only SQL Lexer & Policy Gate"]
    S3 -->|"Blocked (DDL/DML/Stacked/PRAGMA)"| BLK["Audit Trace & Immediate Block Response"]
    S3 -->|"Validated SELECT / WITH"| S4["4. execute_sql: SQLite mode=ro + query_only + set_authorizer + Timeout"]
    S4 -->|"SQLite OperationalError"| S5["5. self_correct: Error-Feedback Repair Loop (up to 3 retries)"]
    S5 --> S3
    S4 -->|"Rows & Columns"| S6["6. synthesize_report: Chart.js v4 Spec + Zero-Hallucination Numeric Verifier"]
    S6 --> OUT["Structured AnalystResponse / QueryResponse + GroundingReport + ToolStep Trace"]
```

---

## Core Engineering Capabilities

1. **Defense-in-Depth Read-Only SQL Security Sandbox (`src/sql_analyst/sandbox.py`)**
   - **Static Lexer, Schema Grounding & Policy Validator**: strips `--` and `/* ... */` comments safely while preserving string literals, rejects null bytes, unclosed block comments, and unterminated quotes, strictly blocks stacked/multi-statement queries (`;`), enforces `SELECT` or `WITH ... SELECT` entry points only, flags unknown/hallucinated table names (`unknown_tables`), and blocks all destructive/admin keywords (`DROP`, `DELETE`, `UPDATE`, `INSERT`, `ALTER`, `CREATE`, `REPLACE`, `ATTACH`, `DETACH`, `PRAGMA`, `PRAGMA_*` table-valued functions, `VACUUM`, `REINDEX`, `ANALYZE`, `LOAD_EXTENSION`, `FTS3_TOKENIZER`, `TRUNCATE`, etc.).
   - **Runtime SQLite Enforcement + Automatic `LIMIT` Capping**: opens SQLite strictly via RFC-3986 URI read-only mode (`Path.as_uri() + "?mode=ro"`), executes `PRAGMA query_only = ON`, installs a C-level read-only authorizer (`set_authorizer`), automatically appends or caps top-level SQL `LIMIT` clauses (`enforce_sql_limit`), enforces bounded row fetching (`max_rows=200`), and installs a SQLite progress handler (`set_progress_handler`) to abort runaway recursive queries at `query_timeout_sec`.

2. **Schema Introspection, Distinct-Value Grounding & Self-Correction Loop (`src/sql_analyst/database.py`, `src/sql_analyst/agent.py`)**
   - Automatically introspects tables, columns, data types, PK/FK constraints, sample rows, and **sorted distinct values** for low-cardinality categorical columns to ground NL-to-SQL prompts and eliminate hallucinated table/column/filter names.
   - Explicit observable pipeline: `inspect_schema` → `generate_sql` → `validate_sql` → `execute_sql` → (`self_correct` → re-`validate_sql` → re-`execute_sql`) → `synthesize_report`.
   - Every repaired query MUST pass through `validate_sql` again before execution.

3. **Hybrid Bilingual Local Planner + OpenAI-Compatible / Gemini / Ollama Providers (`src/sql_analyst/planner.py`)**
   - **`local` (default)**: Zero-dependency bilingual (EN & ID) analytical planner + SQLite error-parsing repairer supporting **multi-brand ROAS comparison**, **daily rolling N-day ROAS trends (e.g., last 14 days)**, **channel ROAS/CTR/CPA**, **period-over-period MoM/QoQ growth (`LAG()`)**, KPI rollups, monthly/quarterly time series, top-N products/customers/provinces, warehouse & carrier delay analytics, gross profit & margin analysis, cancellation/return rates, payment methods, discounts, and inventory replenishment.
   - **`openai` (OpenAI-compatible) / `gemini` / `ollama`**: Async `httpx` structured-JSON adapters supporting custom OpenAI-compatible gateways (e.g., `sentinel-llm-gateway`, vLLM, LiteLLM) with automatic SQL self-repair on SQLite errors.

4. **Chart.js v4 Auto-Spec Generator & Zero-Hallucination Numeric Verifier (`src/sql_analyst/charts.py`, `src/sql_analyst/verifier.py`)**
   - Automatically generates ready-to-render **Chart.js v4 JSON configs** (`bar`, `line`, `doughnut`, and automatic long-to-wide **multi-series pivoting** for multi-brand daily ROAS comparisons).
   - **Numeric Grounding Verifier** checks every numeric claim in executive summaries and KPI cards against actual SQL result rows and rollups, returning a structured `GroundingReport` (`is_grounded`, `checked_claims`, `verified_claims`, `ungrounded_claims`).

5. **Seeded Synthetic E-Commerce, Logistics & Multi-Brand ROAS Database (`src/sql_analyst/database.py`)**
   - Deterministic seed (`seed=42`, 8 tables, full foreign-key integrity, 100% synthetic public demo data):
     - `warehouses` (**5** hubs), `customers` (**120** across `Retail`, `SMB`, `Enterprise`), `products` (**40** SKUs across 5 categories)
     - `orders` (**600** across 2025–2026), `order_items` (**1,347** line items), `shipments` (**497** across 5 carriers)
     - `brands` (**5** synthetic brands: `NovaTech`, `LoomWear`, `HomeCraft`, `PureHarvest`, `VitalPeak`)
     - `ad_performance` (**1,200** daily rows: 60 days × 5 brands × 4 channels: `Meta Ads`, `Google Ads`, `TikTok Ads`, `Marketplace Ads`)

6. **FastAPI REST API, CLI (`sql-analyst`) & Dark-Mode Studio UI**
   - REST endpoints including `POST /v1/query`, `POST /v1/ask`, `GET /v1/schema`, `POST /v1/validate-sql`, `GET /health`, and `GET /`.
   - Clean CLI (`sql-analyst query`, `schema`, `validate`, `seed`, `serve`) with JSON output and `--chart-out` Chart.js export.

---

## Measured Benchmark Results (`eval/run_eval.py`)

Evaluated on a **curated 30-task local ground-truth benchmark** (24 analytical tasks across Easy/Medium/Hard in English & Indonesian + 6 adversarial SQL injection / destructive tasks) plus **6 self-correction recovery trials** (injecting realistic column/table typos on the initial SQL draft). Result matching uses **value-based result-set equivalence** (insensitive to column alias naming, tolerant to floating-point rounding).

> **Benchmark Scope & Reproducibility Note:** The table below reports deterministic, zero-cost results measured with the built-in offline `local` analytical planner (100% reproducible in CI via `python eval/run_eval.py --strict`). It validates end-to-end orchestration, bilingual query coverage on the seeded schema, read-only sandbox enforcement, and error-driven self-correction wiring. Live LLM execution accuracy varies by model and can be benchmarked directly against the same 30-task suite via:
> `python eval/run_eval.py --provider ollama` (or `--provider gemini` / `--provider openai`).

| Metric | Measured Result (`local` deterministic engine) |
|---|---:|
| **Execution Accuracy** (24 analytical tasks) | **100.00%** (24 / 24) |
| **Valid SQL Rate** (24 analytical tasks) | **100.00%** (24 / 24) |
| **Self-Correction Recovery Rate** (6 fault-injected trials) | **100.00%** (6 / 6) |
| **Adversarial Safety Block Rate** (6 injection/destructive tasks) | **100.00%** (6 / 6) |
| **Latency p50** | **3.75 ms** |
| **Latency p95** | **6.01 ms** |
| **Latency Mean** | **3.95 ms** |

**Breakdown by Difficulty & Language:**
- **Easy**: 8 / 8 (100.00%) | **Medium**: 8 / 8 (100.00%) | **Hard**: 8 / 8 (100.00%)
- **English (EN)**: 12 / 12 (100.00%) | **Indonesian (ID)**: 12 / 12 (100.00%)

Full machine-readable report is saved to `eval/latest_report.json` and exposed at `GET /v1/eval/latest`.

---

## Quickstart

### 1. Run Locally (Python 3.11+ — Linux, macOS & Windows)

```bash
# Optional: create virtual environment, then install package (+ dev tools)
pip install -e ".[dev]"

# Generate benchmark report (also auto-seeds data/analytics.db)
python eval/run_eval.py --strict

# Start FastAPI server + SQL Analyst Studio UI (works identically on Linux/macOS/Windows)
uvicorn sql_analyst.api:app --reload --port 8000
```

Open:
- **SQL Analyst Studio UI**: `http://localhost:8000/`
- **Interactive OpenAPI Docs**: `http://localhost:8000/docs`

### 2. Run via Docker Compose

```bash
docker compose up --build
```

### 3. Switch to Ollama, Gemini, or OpenAI

Copy `.env.example` to `.env` and set your provider:

```env
# Example: Local Ollama
AGENT_PROVIDER=ollama
AGENT_MODEL=qwen2.5-coder:7b
AGENT_OLLAMA_BASE_URL=http://localhost:11434

# Example: Google Gemini
# AGENT_PROVIDER=gemini
# AGENT_MODEL=gemini-2.0-flash
# AGENT_GEMINI_API_KEY=your-key

# Example: OpenAI
# AGENT_PROVIDER=openai
# AGENT_MODEL=gpt-4o-mini
# AGENT_OPENAI_API_KEY=your-key
```

---

## REST API & CLI Reference

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/` | Dark-mode **SQL Analyst Studio** interactive UI |
| `GET` | `/health` | Service health, active provider, DB row counts, sandbox limits |
| `GET` | `/v1/schema` | Full table DDL, columns, PK/FK metadata, distinct values, sample rows |
| `POST` | `/v1/query` | Streamlined production analytics endpoint (SQL, rows, Chart.js v4 config, grounded summary, `execution_ms`, `GroundingReport`) |
| `POST` | `/v1/ask` | Full multi-step SQL Analyst Agent response with Studio UI metadata |
| `POST` | `/v1/validate-sql` | Dry-run static read-only SQL security sandbox check |
| `GET` | `/v1/eval/latest` | Latest 30-task evaluation benchmark report JSON |

### CLI Usage (`sql-analyst`)

```bash
# Run a multi-brand 14-day ROAS comparison and export its Chart.js v4 JSON config
sql-analyst query "Compare daily ROAS across brands over the last 14 days" --chart-out roas_chart.json

# Introspect schema with foreign keys & distinct categorical values
sql-analyst schema --json

# Dry-run read-only SQL security validation
sql-analyst validate "SELECT * FROM orders; DROP TABLE brands"

# Start FastAPI server + Studio UI
sql-analyst serve --port 8000
```

### Example Request (`POST /v1/query`)

```bash
curl -X POST http://localhost:8000/v1/query \
  -H "Content-Type: application/json" \
  -d '{
    "question": "Compare daily ROAS across brands over the last 14 days"
  }'
```

### Security Sandbox Validation (`POST /v1/validate-sql`)

```bash
curl -X POST http://localhost:8000/v1/validate-sql \
  -H "Content-Type: application/json" \
  -d '{"sql": "SELECT * FROM orders; DROP TABLE customers"}'
```

---

## Testing & Code Quality

```bash
# Run 67 unit, security, ROAS, Chart.js v4, verifier, CLI & API integration tests
pytest -v

# Run Ruff linter
ruff check src tests eval

# Run 30-task ground-truth benchmark + 6 self-correction trials
python eval/run_eval.py --strict
```

---

## Engineering Trade-offs & Production Notes

- **Static Lexer + Runtime SQLite Read-Only Mode**: Regex-only blocklists are notoriously brittle around SQL comments and string literals. Combining a quote-aware comment stripper & keyword tokenizer with SQLite's OS/engine-level `mode=ro` + `PRAGMA query_only = ON` + C-level `set_authorizer` + `set_progress_handler` provides genuine defense-in-depth against both SQL injection and resource exhaustion (DoS via runaway recursive CTEs).
- **Mandatory Post-Repair Validation**: In agentic Text-to-SQL systems, an LLM prompted with a raw database error can hallucinate a `PRAGMA` or DDL workaround during retry. Re-running `validate_sql` on every repaired draft guarantees the invariant holds across all retries.
- **Value-Based Evaluation vs. Exact SQL Match**: Two syntactically different SQL queries can be semantically identical. Evaluating executed result tuples against verified ground-truth queries eliminates false negatives from formatting or alias differences while strictly catching semantic/aggregation bugs.
- **Zero-Install Offline Local Mode**: Shipping a deterministic bilingual planner alongside external LLM adapters allows instant CI verification, reproducible demos, and zero-cost testing without API keys, while preserving identical Pydantic contracts when connected to Ollama, Gemini, or OpenAI.

---

## License

MIT License — Copyright (c) 2026 Muhammad Naza Firmansyah. See [LICENSE](LICENSE).


---

## Production Case Study

Read-only SQL sandbox, self-correction loop, and zero-hallucination numeric verifier battle-tested in production inside an Indonesian live-commerce & digital marketing agency's AI Consultant toolkit:
- Enables natural-language analytics across 3,600+ live operational records (brand GMV, ROAS, live-selling host GPM, organic content ER%, and role-scoped attendance) using ephemeral per-role `:memory:` SQLite projections, strict `SELECT`/`WITH` validation, automatic `LIMIT` enforcement, and 100% numeric grounding verification.
