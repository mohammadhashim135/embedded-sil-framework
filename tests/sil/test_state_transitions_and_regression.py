"""State transition and regression SIL tests against compiled C binary."""

import pytest

from sil.runner import SILRunner
from simulator.sensor_simulator import SensorFrame, SensorReading


def _frame(
    tick: int,
    rpm: float,
    load: float,
    rpm_present: bool = True,
) -> SensorFrame:
    return SensorFrame(
        tick=tick,
        dt_ms=500,
        readings={
            "rpm": SensorReading("rpm", rpm if rpm_present else None, rpm_present),
            "coolant_temp": SensorReading("coolant_temp", 80.0 + tick * 0.05, True),
            "oil_pressure": SensorReading("oil_pressure", 400.0 + tick * 0.1 if rpm > 50 else 0.0, True),
            "battery_voltage": SensorReading("battery_voltage", 27.5 if rpm >= 600 else 25.0, True),
            "load_pct": SensorReading("load_pct", load, True),
        },
    )


@pytest.mark.sil
def test_state_transitions_and_load_hysteresis():
    runner = SILRunner()
    frames = [
        _frame(1, 0.0, 0.0),      # OFF
        _frame(2, 320.0, 0.0),    # STARTING
        _frame(3, 750.0, 0.0),    # IDLE
        _frame(4, 1500.0, 50.0),  # NORMAL_LOAD
        _frame(5, 1500.0, 76.0),  # HIGH_LOAD (>75%)
        _frame(6, 1500.0, 73.0),  # stays HIGH_LOAD due to 72% hysteresis!
        _frame(7, 1500.0, 71.0),  # returns to NORMAL_LOAD (<72%)
        _frame(8, 350.0, 0.0),    # SHUTDOWN
        _frame(9, 10.0, 0.0),     # OFF
    ]
    res = runner.run_frames(frames, scenario_name="state_hysteresis", write_log=False)
    states = [o.state for o in res.ecu_outputs]
    assert states == [
        "OFF",
        "STARTING",
        "IDLE",
        "NORMAL_LOAD",
        "HIGH_LOAD",
        "HIGH_LOAD",
        "NORMAL_LOAD",
        "SHUTDOWN",
        "OFF",
    ]


@pytest.mark.sil
@pytest.mark.regression
def test_regression_rpm_disconnect_holds_state_safely():
    """Regression: RPM sensor dropout must hold last valid operating state instead of falsely jumping to OFF."""
    runner = SILRunner()
    frames = [
        _frame(1, 1500.0, 55.0, rpm_present=True),
        _frame(2, 1500.0, 55.0, rpm_present=False),
        _frame(3, 1500.0, 55.0, rpm_present=False),
    ]
    res = runner.run_frames(frames, scenario_name="regression_rpm_hold", write_log=False)
    assert res.ecu_outputs[0].state == "NORMAL_LOAD"
    assert res.ecu_outputs[1].state == "NORMAL_LOAD"
    assert res.ecu_outputs[2].state == "NORMAL_LOAD"
    assert "FLT_005" in res.ecu_outputs[2].active_fault_ids
