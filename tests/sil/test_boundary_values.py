"""Boundary-value and debounce SIL tests against the compiled C binary."""

import pytest

from sil.runner import SILRunner
from simulator.sensor_simulator import SensorFrame, SensorReading


def _frame(
    tick: int,
    rpm: float = 1500.0,
    coolant_temp: float = 82.0,
    oil_pressure: float = 430.0,
    battery_voltage: float = 27.6,
    load_pct: float = 55.0,
    clear_faults: bool = False,
) -> SensorFrame:
    return SensorFrame(
        tick=tick,
        dt_ms=500,
        clear_faults=clear_faults,
        readings={
            "rpm": SensorReading("rpm", rpm, True),
            "coolant_temp": SensorReading("coolant_temp", coolant_temp, True),
            "oil_pressure": SensorReading("oil_pressure", oil_pressure, True),
            "battery_voltage": SensorReading("battery_voltage", battery_voltage, True),
            "load_pct": SensorReading("load_pct", load_pct, True),
        },
    )


@pytest.mark.sil
@pytest.mark.boundary
def test_coolant_temp_exact_boundaries_and_debounce():
    runner = SILRunner()
    # 99.9 C for 5 ticks -> below 100.0 C threshold -> no fault
    frames = [_frame(t, coolant_temp=99.9) for t in range(1, 6)]
    res = runner.run_frames(frames, scenario_name="boundary_coolant_below", write_log=False)
    assert "FLT_001" not in res.all_faults_seen()

    # 100.0 C for 2 ticks (< debounce 3) -> still no fault; 3rd tick -> WARNING; 108.0 C x3 -> CRITICAL
    frames = [
        _frame(1, coolant_temp=100.0),
        _frame(2, coolant_temp=100.0),
        _frame(3, coolant_temp=100.0),
        _frame(4, coolant_temp=108.0),
        _frame(5, coolant_temp=108.0),
        _frame(6, coolant_temp=108.0),
    ]
    res = runner.run_frames(frames, scenario_name="boundary_coolant_exact", write_log=False)
    assert "FLT_001" not in res.ecu_outputs[1].active_fault_ids  # tick 2
    assert "FLT_001" in res.ecu_outputs[2].active_fault_ids      # tick 3
    assert res.ecu_outputs[2].health == "WARNING"
    assert res.ecu_outputs[5].health == "CRITICAL"
    assert res.ecu_outputs[5].shutdown_requested is True


@pytest.mark.sil
@pytest.mark.boundary
def test_oil_pressure_exact_boundaries():
    runner = SILRunner()
    # 200.1 kPa at 1500 RPM -> OK
    res_ok = runner.run_frames(
        [_frame(t, oil_pressure=200.1) for t in range(1, 6)],
        scenario_name="boundary_oil_above",
        write_log=False,
    )
    assert "FLT_002" not in res_ok.all_faults_seen()

    # 200.0 kPa at 1500 RPM -> WARNING; 120.0 kPa -> CRITICAL
    frames = [_frame(t, oil_pressure=200.0) for t in range(1, 4)] + [
        _frame(t, oil_pressure=120.0) for t in range(4, 7)
    ]
    res_fault = runner.run_frames(frames, scenario_name="boundary_oil_exact", write_log=False)
    assert res_fault.ecu_outputs[2].health == "WARNING"
    assert "FLT_002" in res_fault.ecu_outputs[2].active_fault_ids
    assert res_fault.ecu_outputs[5].health == "CRITICAL"


@pytest.mark.sil
@pytest.mark.boundary
def test_overspeed_exact_boundaries():
    runner = SILRunner()
    # 1650.0 RPM is NOT > 1650.0 -> OK
    res_ok = runner.run_frames(
        [_frame(t, rpm=1650.0) for t in range(1, 6)],
        scenario_name="boundary_rpm_exact_max",
        write_log=False,
    )
    assert "FLT_004" not in res_ok.all_faults_seen()

    # 1650.1 RPM > 1650.0 -> WARNING
    res_warn = runner.run_frames(
        [_frame(t, rpm=1650.1) for t in range(1, 5)],
        scenario_name="boundary_rpm_warn",
        write_log=False,
    )
    assert "FLT_004" in res_warn.ecu_outputs[2].active_fault_ids
    assert res_warn.ecu_outputs[2].health == "WARNING"


@pytest.mark.sil
@pytest.mark.boundary
def test_battery_voltage_and_crank_grace_boundary():
    runner = SILRunner()
    # During STARTING (rpm=320), battery sag to 20.5 V (> crit 19.0 V) must NOT trigger FLT_003
    res_crank = runner.run_frames(
        [_frame(t, rpm=320.0, oil_pressure=110.0, battery_voltage=20.5, load_pct=0.0) for t in range(1, 6)],
        scenario_name="boundary_batt_crank",
        write_log=False,
    )
    assert "FLT_003" not in res_crank.all_faults_seen()

    # While running (rpm=1500), 22.0 V triggers WARNING; 19.0 V triggers CRITICAL
    frames = [_frame(t, battery_voltage=22.0) for t in range(1, 4)] + [
        _frame(t, battery_voltage=19.0) for t in range(4, 7)
    ]
    res_low = runner.run_frames(frames, scenario_name="boundary_batt_low", write_log=False)
    assert "FLT_003" in res_low.ecu_outputs[2].active_fault_ids
    assert res_low.ecu_outputs[2].health == "WARNING"
    assert res_low.ecu_outputs[5].health == "CRITICAL"


@pytest.mark.sil
@pytest.mark.boundary
def test_abnormal_load_boundary_in_idle_and_overload():
    runner = SILRunner()
    # IDLE (750 RPM) with 25.0% load -> OK; 25.1% -> FLT_008
    res_idle_ok = runner.run_frames(
        [_frame(t, rpm=750.0, load_pct=25.0) for t in range(1, 5)],
        scenario_name="boundary_idle_load_ok",
        write_log=False,
    )
    assert "FLT_008" not in res_idle_ok.all_faults_seen()

    res_idle_bad = runner.run_frames(
        [_frame(t, rpm=750.0, load_pct=25.1) for t in range(1, 5)],
        scenario_name="boundary_idle_load_bad",
        write_log=False,
    )
    assert "FLT_008" in res_idle_bad.ecu_outputs[2].active_fault_ids
