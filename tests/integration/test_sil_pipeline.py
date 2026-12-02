"""Phase 6 Integration Tests: Python simulator -> Compiled C Binary SIL Pipeline."""

from pathlib import Path
import pytest

from sil.compiler import ensure_compiled
from sil.runner import SILRunner
from sil.validator import SILValidator
from simulator.profiles import load_scenarios


PROJECT_ROOT = Path(__file__).resolve().parents[2]
SCENARIOS_PATH = PROJECT_ROOT / "config" / "scenarios.json"


@pytest.mark.integration
def test_compiled_binary_exists_and_executes():
    binary = ensure_compiled(PROJECT_ROOT)
    assert binary.exists()
    assert binary.is_file()

    runner = SILRunner(binary_path=binary)
    scenarios = load_scenarios(SCENARIOS_PATH)
    result = runner.run_profile(scenarios["nominal_lifecycle"], seed=42)

    assert result.exit_code == 0
    assert len(result.ecu_outputs) == len(result.sensor_frames)
    assert result.log_path is not None and result.log_path.exists()

    report = SILValidator.validate(result, scenarios["nominal_lifecycle"].expected)
    assert report.passed, f"Nominal lifecycle validation errors: {report.errors}"
