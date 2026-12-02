"""Pytest configuration and automated JSON/log test reporting hooks."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

import pytest


PROJECT_ROOT = Path(__file__).resolve().parent.parent
REPORTS_DIR = PROJECT_ROOT / "reports"
LOGS_DIR = PROJECT_ROOT / "logs"

_TEST_RESULTS: List[Dict[str, Any]] = []


def pytest_configure(config: pytest.Config) -> None:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    _TEST_RESULTS.clear()


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item: pytest.Item, call: pytest.CallInfo[Any]):
    outcome = yield
    report = outcome.get_result()
    if report.when == "call" or (report.when == "setup" and report.failed):
        markers = [m.name for m in item.iter_markers() if m.name != "parametrize"]
        entry: Dict[str, Any] = {
            "nodeid": report.nodeid,
            "name": item.name,
            "outcome": report.outcome,
            "duration_s": round(float(report.duration), 4),
            "markers": markers,
        }
        if report.failed and report.longrepr:
            entry["failure_detail"] = str(report.longrepr)
        _TEST_RESULTS.append(entry)


def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> None:
    passed = sum(1 for r in _TEST_RESULTS if r["outcome"] == "passed")
    failed = sum(1 for r in _TEST_RESULTS if r["outcome"] == "failed")
    skipped = sum(1 for r in _TEST_RESULTS if r["outcome"] == "skipped")
    total = len(_TEST_RESULTS)

    scenarios_summary = [
        r for r in _TEST_RESULTS if "test_configured_sil_scenario" in r["name"]
    ]
    failed_details = [r for r in _TEST_RESULTS if r["outcome"] == "failed"]

    summary = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "exit_status": exitstatus,
        "summary": {
            "total": total,
            "passed": passed,
            "failed": failed,
            "skipped": skipped,
            "pass_rate_pct": round((passed / total * 100.0) if total else 0.0, 2),
        },
        "scenario_results": scenarios_summary,
        "failed_tests": failed_details,
        "all_tests": _TEST_RESULTS,
    }

    (REPORTS_DIR / "sil_summary.json").write_text(
        json.dumps(summary, indent=2),
        encoding="utf-8",
    )

    log_lines = [
        f"SIL Pytest Run @ {summary['generated_at_utc']}",
        f"Total={total} Passed={passed} Failed={failed} Skipped={skipped} ExitStatus={exitstatus}",
        "-" * 72,
    ]
    for r in _TEST_RESULTS:
        log_lines.append(f"[{r['outcome'].upper():6s}] ({r['duration_s']:.4f}s) {r['nodeid']}")
        if "failure_detail" in r:
            log_lines.append(r["failure_detail"])

    (LOGS_DIR / "pytest_run.log").write_text("\n".join(log_lines) + "\n", encoding="utf-8")
