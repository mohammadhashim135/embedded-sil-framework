"""Phase 7 SIL Tests: Verify all 8 fault scenarios against compiled C binary."""

from pathlib import Path
import pytest

from sil.runner import SILRunner
from sil.validator import SILValidator
from simulator.profiles import load_scenarios


PROJECT_ROOT = Path(__file__).resolve().parents[2]
SCENARIOS_PATH = PROJECT_ROOT / "config" / "scenarios.json"


FAULT_SCENARIO_NAMES = [
    "nominal_lifecycle",
    "coolant_overheat",
    "low_oil_pressure",
    "low_battery_voltage",
    "engine_overspeed",
    "abnormal_engine_load",
    "sensor_disconnection",
    "sensor_invalid_data",
    "sensor_stuck",
]


@pytest.mark.sil
@pytest.mark.parametrize("scenario_name", FAULT_SCENARIO_NAMES)
def test_configured_sil_scenario(scenario_name: str):
    scenarios = load_scenarios(SCENARIOS_PATH)
    profile = scenarios[scenario_name]
    runner = SILRunner()
    result = runner.run_profile(profile, seed=42, enable_baseline_noise=True)
    report = SILValidator.validate(result, profile.expected)
    assert report.passed, f"{scenario_name} failed: {report.errors}"
