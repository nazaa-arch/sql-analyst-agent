"""Command-line interface for SQL Analyst Agent (`sql-analyst`)."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path
from typing import Any

from sql_analyst import __version__
from sql_analyst.agent import SQLAnalystAgent
from sql_analyst.config import Settings
from sql_analyst.database import ensure_database, get_schema_info, seed_database
from sql_analyst.sandbox import validate_sql


def _build_settings(db_path: str | None = None, provider: str | None = None) -> Settings:
    cfg = Settings.from_env()
    if db_path:
        cfg.db_path = str(Path(db_path))
    if provider:
        cfg.provider = provider  # type: ignore[assignment]
    return cfg


def _format_ascii_table(columns: list[str], rows: list[dict[str, Any]], max_rows: int = 20) -> str:
    if not columns or not rows:
        return "(0 rows)"
    shown = rows[:max_rows]
    widths = {
        col: max(len(col), *(len(str(r.get(col, ""))) for r in shown))
        for col in columns
    }
    header = " | ".join(col.ljust(widths[col]) for col in columns)
    sep = "-+-".join("-" * widths[col] for col in columns)
    body = [
        " | ".join(str(r.get(col, "")).ljust(widths[col]) for col in columns)
        for r in shown
    ]
    lines = [header, sep, *body]
    if len(rows) > max_rows:
        lines.append(f"... ({len(rows) - max_rows} more rows omitted)")
    return "\n".join(lines)


def _cmd_query(args: argparse.Namespace) -> int:
    cfg = _build_settings(db_path=args.db, provider=args.provider)
    ensure_database(cfg.db_path)
    agent = SQLAnalystAgent(cfg)
    resp = asyncio.run(
        agent.ask(
            question=args.question,
            provider_override=args.provider,
            max_retries_override=args.max_retries,
            simulate_initial_error=args.simulate_error,
        )
    )

    if args.chart_out and resp.chart and resp.chart.chartjs_config:
        out_path = Path(args.chart_out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(
            json.dumps(resp.chart.chartjs_config, indent=2),
            encoding="utf-8",
        )

    if args.json:
        payload = {
            "status": resp.status,
            "question": resp.question,
            "sql": resp.sql,
            "summary": resp.summary,
            "row_count": resp.execution.row_count if resp.execution else 0,
            "execution_ms": resp.execution.execution_time_ms if resp.execution else resp.total_latency_ms,
            "rows": resp.execution.rows if resp.execution else [],
            "chartjs_config": resp.chart.chartjs_config if resp.chart else None,
            "grounding": resp.grounding.model_dump() if resp.grounding else None,
            "error_message": resp.error_message,
        }
        print(json.dumps(payload, indent=2))
        return 0 if resp.status == "completed" else 1

    print(f"Status   : {resp.status.upper()} ({resp.total_latency_ms:.2f} ms)")
    print(f"Provider : {resp.provider}")
    print(f"Summary  : {resp.summary}")
    if resp.grounding:
        print(
            f"Grounding: {'VERIFIED' if resp.grounding.is_grounded else 'WARNING'} "
            f"({resp.grounding.verified_claims}/{resp.grounding.checked_claims} numeric claims)"
        )
    print(f"\nSQL:\n{resp.sql}\n")
    if resp.execution:
        print(_format_ascii_table(resp.execution.columns, resp.execution.rows))
    if resp.chart and resp.chart.chartjs_config:
        print(
            f"\nChart.js v4: type='{resp.chart.chartjs_config['type']}', "
            f"datasets={len(resp.chart.chartjs_config['data']['datasets'])}, "
            f"labels={len(resp.chart.chartjs_config['data']['labels'])}"
        )
    if resp.error_message:
        print(f"\nError: {resp.error_message}", file=sys.stderr)
    return 0 if resp.status == "completed" else 1


def _cmd_schema(args: argparse.Namespace) -> int:
    cfg = _build_settings(db_path=args.db)
    schema = get_schema_info(cfg.db_path, sample_limit=2)
    if args.json:
        print(schema.model_dump_json(indent=2))
        return 0
    print(f"Database: {schema.db_path} ({schema.table_count} tables, {schema.total_rows:,} total rows)\n")
    for tbl in schema.tables:
        print(f"  {tbl.name} ({tbl.row_count:,} rows)")
        for col in tbl.columns:
            fk = f" -> {col.foreign_key}" if col.foreign_key else ""
            samples = f" values={col.sample_values}" if col.sample_values else ""
            print(f"    - {col.name}: {col.data_type}{fk}{samples}")
    return 0


def _cmd_validate(args: argparse.Namespace) -> int:
    res = validate_sql(args.sql)
    if args.json:
        print(res.model_dump_json(indent=2))
    else:
        status = "VALID (READ-ONLY)" if res.is_valid else "BLOCKED"
        print(f"Status    : {status}")
        print(f"Statement : {res.statement_type}")
        print(f"Tables    : {', '.join(res.tables_referenced) or 'none'}")
        if res.blocked_reasons:
            print("Reasons   :")
            for reason in res.blocked_reasons:
                print(f"  - {reason}")
    return 0 if res.is_valid else 2


def _cmd_seed(args: argparse.Namespace) -> int:
    cfg = _build_settings(db_path=args.db)
    path = seed_database(cfg.db_path, force=args.force)
    info = get_schema_info(path, sample_limit=1)
    print(f"Seeded {path} ({info.table_count} tables, {info.total_rows:,} total rows).")
    return 0


def _cmd_serve(args: argparse.Namespace) -> int:
    import uvicorn

    uvicorn.run(
        "sql_analyst.api:app",
        host=args.host,
        port=args.port,
        reload=args.reload,
    )
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="sql-analyst",
        description="Zero-hallucination read-only SQL Analyst Agent CLI.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p_query = sub.add_parser("query", help="Ask a natural-language analytics question.")
    p_query.add_argument("question", help="Natural-language analytics question (EN or ID).")
    p_query.add_argument("--db", default=None, help="Path to SQLite database.")
    p_query.add_argument(
        "--provider",
        choices=("local", "ollama", "gemini", "openai"),
        default=None,
        help="Planner provider override.",
    )
    p_query.add_argument("--max-retries", type=int, default=None, help="Max SQL self-repair retries.")
    p_query.add_argument("--simulate-error", action="store_true", help="Inject draft SQL fault to test self-repair.")
    p_query.add_argument("--json", action="store_true", help="Emit structured JSON output.")
    p_query.add_argument("--chart-out", default=None, help="Write Chart.js v4 JSON config to file.")
    p_query.set_defaults(func=_cmd_query)

    p_schema = sub.add_parser("schema", help="Introspect database tables, FKs, and distinct values.")
    p_schema.add_argument("--db", default=None, help="Path to SQLite database.")
    p_schema.add_argument("--json", action="store_true", help="Emit JSON schema.")
    p_schema.set_defaults(func=_cmd_schema)

    p_val = sub.add_parser("validate", help="Dry-run strict read-only SQL sandbox validator.")
    p_val.add_argument("sql", help="SQL query string to validate.")
    p_val.add_argument("--json", action="store_true", help="Emit JSON validation result.")
    p_val.set_defaults(func=_cmd_validate)

    p_seed = sub.add_parser("seed", help="Create/re-seed synthetic e-commerce & ROAS SQLite database.")
    p_seed.add_argument("--db", default=None, help="Path to SQLite database.")
    p_seed.add_argument("--force", action="store_true", help="Overwrite existing database.")
    p_seed.set_defaults(func=_cmd_seed)

    p_serve = sub.add_parser("serve", help="Start FastAPI server and SQL Analyst Studio UI.")
    p_serve.add_argument("--host", default="127.0.0.1", help="Bind host.")
    p_serve.add_argument("--port", type=int, default=8000, help="Bind port.")
    p_serve.add_argument("--reload", action="store_true", help="Enable auto-reload.")
    p_serve.set_defaults(func=_cmd_serve)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
