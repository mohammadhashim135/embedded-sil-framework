"""Unit tests for SILValidator and C/C++ module test suite."""

import subprocess
from pathlib import Path
import pytest

from sil.compiler import PROJECT_ROOT, build_c_tests
from sil.runner import ECUTickOutput, SILRunResult
from sil.validator import SILValidator


@pytest.mark.unit
def test_c_module_unit_suite_passes():
    test_bin = build_c_tests(PROJECT_ROOT)
    proc = subprocess.run([str(test_bin)], capture_output=True, text=True, check=False)
    assert proc.returncode == 0, f"C unit tests failed:\n{proc.stdout}\n{proc.stderr}"


@pytest.mark.unit
def test_sil_validator_detects_missing_and_forbidden_faults():
    out = ECUTickOutput(
        tick=1,
        state="NORMAL_LOAD",
        health="WARNING",
        warning=True,
        shutdown_requested=False,
        filtered={"rpm": 1500.0, "coolant_temp": 102.0, "oil_pressure": 400.0, "battery_voltage": 27.5, "load_pct": 55.0},
        sensor_health={"rpm": "OK", "coolant_temp": "OK", "oil_pressure": "OK", "battery_voltage": "OK", "load_pct": "OK"},
        active_faults=[{"id": "FLT_001"}],
        fault_count=1,
    )
    res = SILRunResult(
        scenario_name="unit_mock",
        binary_path=Path("build/diesel_ecu"),
        config_path=None,
        plant_snapshots=[],
        sensor_frames=[object()],  # type: ignore[list-item]
        ecu_outputs=[out],
        duration_ms=1.0,
        exit_code=0,
        stderr="",
    )
    rep_ok = SILValidator.validate(res, {"expect_faults": ["FLT_001"], "final_health": "WARNING"})
    assert rep_ok.passed

    rep_bad = SILValidator.validate(res, {"expect_faults": ["FLT_002"], "forbid_faults": ["FLT_001"]})
    assert not rep_bad.passed
    assert len(rep_bad.errors) == 2
