"""CLI integration tests for `sql-analyst`."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from sql_analyst.cli import main


def test_cli_seed_schema_validate_and_query(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    db_file = tmp_path / "cli_test.db"
    chart_file = tmp_path / "roas_chart.json"

    # 1. seed
    rc = main(["seed", "--db", str(db_file), "--force"])
    assert rc == 0
    assert db_file.is_file()
    out_seed = capsys.readouterr().out
    assert "8 tables" in out_seed

    # 2. schema --json
    rc_schema = main(["schema", "--db", str(db_file), "--json"])
    assert rc_schema == 0
    schema_data = json.loads(capsys.readouterr().out)
    assert schema_data["table_count"] == 8

    # 3. validate (safe vs blocked)
    assert main(["validate", "SELECT COUNT(*) FROM brands", "--json"]) == 0
    val_ok = json.loads(capsys.readouterr().out)
    assert val_ok["is_valid"] is True

    assert main(["validate", "DROP TABLE brands", "--json"]) == 2
    val_bad = json.loads(capsys.readouterr().out)
    assert val_bad["is_valid"] is False

    # 4. query --json --chart-out
    rc_q = main(
        [
            "query",
            "Compare ROAS across brands over the last 14 days",
            "--db",
            str(db_file),
            "--json",
            "--chart-out",
            str(chart_file),
        ]
    )
    assert rc_q == 0
    q_data = json.loads(capsys.readouterr().out)
    assert q_data["status"] == "completed"
    assert q_data["row_count"] == 5
    assert q_data["grounding"]["is_grounded"] is True
    assert chart_file.is_file()
    saved_chart = json.loads(chart_file.read_text(encoding="utf-8"))
    assert saved_chart["type"] == "bar"
    assert len(saved_chart["data"]["labels"]) == 5
