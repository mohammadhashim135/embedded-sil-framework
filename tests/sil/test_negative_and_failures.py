"""Negative, sensor-failure, and fault-clearing SIL tests against compiled C binary."""

import pytest

from sil.runner import SILRunner
from simulator.sensor_simulator import SENSOR_CHANNELS, SensorFrame, SensorReading


def _frame(
    tick: int,
    missing: set[str] | None = None,
    overrides: dict[str, float] | None = None,
    clear_faults: bool = False,
) -> SensorFrame:
    missing = missing or set()
    overrides = overrides or {}
    defaults = {
        "rpm": 1500.0,
        "coolant_temp": 82.0,
        "oil_pressure": 430.0,
        "battery_voltage": 27.6,
        "load_pct": 55.0,
    }
    defaults.update(overrides)
    readings = {}
    for ch in SENSOR_CHANNELS:
        if ch in missing:
            readings[ch] = SensorReading(ch, None, present=False)
        else:
            readings[ch] = SensorReading(ch, defaults[ch], present=True)
    return SensorFrame(tick=tick, dt_ms=500, readings=readings, clear_faults=clear_faults)


@pytest.mark.sil
@pytest.mark.negative
def test_malformed_json_handled_gracefully_without_crash():
    runner = SILRunner()
    valid_line = (
        '{"tick":1,"dt_ms":500,"clear_faults":false,"sensors":{'
        '"rpm":{"value":1500.0,"present":true},'
        '"coolant_temp":{"value":82.0,"present":true},'
        '"oil_pressure":{"value":430.0,"present":true},'
        '"battery_voltage":{"value":27.6,"present":true},'
        '"load_pct":{"value":55.0,"present":true}}}'
    )
    responses = runner.run_raw_lines([
        "not json at all",
        '{"tick": 1}',
        '{"tick": 2, "sensors": {"rpm": {"value": null, "present": true}}}',
        valid_line,
    ])
    assert responses[0] == {"error": "malformed_input"}
    assert responses[1] == {"error": "malformed_input"}
    assert responses[2] == {"error": "malformed_input"}
    assert responses[3]["tick"] == 1
    assert responses[3]["state"] == "NORMAL_LOAD"


@pytest.mark.sil
@pytest.mark.negative
@pytest.mark.parametrize(
    "channel,bad_val",
    [
        ("rpm", -10.0),
        ("rpm", 4500.0),
        ("coolant_temp", -60.0),
        ("coolant_temp", 250.0),
        ("oil_pressure", -5.0),
        ("oil_pressure", 1200.0),
        ("battery_voltage", -1.0),
        ("battery_voltage", 45.0),
        ("load_pct", -2.0),
        ("load_pct", 180.0),
    ],
)
def test_out_of_range_all_channels(channel: str, bad_val: float):
    runner = SILRunner()
    frames = [
        _frame(1),
        _frame(2, overrides={channel: bad_val}),
        _frame(3, overrides={channel: bad_val}),
    ]
    res = runner.run_frames(frames, scenario_name=f"oor_{channel}", write_log=False)
    assert res.ecu_outputs[1].sensor_health[channel] == "OUT_OF_RANGE"
    assert "FLT_006" in res.ecu_outputs[1].active_fault_ids


@pytest.mark.sil
@pytest.mark.negative
@pytest.mark.parametrize("channel", SENSOR_CHANNELS)
def test_missing_sensor_all_channels(channel: str):
    runner = SILRunner()
    frames = [
        _frame(1),
        _frame(2, missing={channel}),
        _frame(3, missing={channel}),
    ]
    res = runner.run_frames(frames, scenario_name=f"missing_{channel}", write_log=False)
    assert res.ecu_outputs[2].sensor_health[channel] == "DISCONNECTED"
    assert "FLT_005" in res.ecu_outputs[2].active_fault_ids


@pytest.mark.sil
def test_explicit_clear_faults_command():
    runner = SILRunner()
    frames = [
        _frame(1, overrides={"coolant_temp": 105.0}),
        _frame(2, overrides={"coolant_temp": 105.0}),
        _frame(3, overrides={"coolant_temp": 105.0}),  # FLT_001 active
        _frame(4, overrides={"coolant_temp": 95.0}, clear_faults=True),  # Not yet <=92, cleared explicitly!
    ]
    res = runner.run_frames(frames, scenario_name="clear_faults_cmd", write_log=False)
    assert "FLT_001" in res.ecu_outputs[2].active_fault_ids
    assert "FLT_001" not in res.ecu_outputs[3].active_fault_ids
    assert res.ecu_outputs[3].health == "HEALTHY"


@pytest.mark.sil
@pytest.mark.negative
def test_sensor_drift_triggers_threshold_fault():
    from simulator.engine_model import DieselEngineModel, EngineState
    from simulator.sensor_simulator import SensorFaultMode, SensorFaultRule, SensorSimulator

    engine = DieselEngineModel()
    engine.set_operating_command(EngineState.NORMAL_LOAD, target_load_pct=55.0)
    snaps = [engine.step(dt_s=0.5) for _ in range(30)]

    sim = SensorSimulator(
        rules=[
            SensorFaultRule(
                channel="coolant_temp",
                mode=SensorFaultMode.DRIFT,
                start_tick=10,
                end_tick=25,
                params={"rate_per_tick": 3.5},
            )
        ],
        seed=42,
        enable_baseline_noise=True,
    )
    frames = sim.simulate_stream(snaps, dt_s=0.5)
    res = SILRunner().run_frames(frames, scenario_name="sensor_drift_sil", write_log=False)
    assert "FLT_001" in res.all_faults_seen()


@pytest.mark.sil
@pytest.mark.negative
def test_intermittent_sensor_dropout_detected():
    from simulator.engine_model import DieselEngineModel, EngineState
    from simulator.sensor_simulator import SensorFaultMode, SensorFaultRule, SensorSimulator

    engine = DieselEngineModel()
    engine.set_operating_command(EngineState.NORMAL_LOAD, target_load_pct=55.0)
    snaps = [engine.step(dt_s=0.5) for _ in range(25)]

    sim = SensorSimulator(
        rules=[
            SensorFaultRule(
                channel="oil_pressure",
                mode=SensorFaultMode.INTERMITTENT,
                start_tick=8,
                end_tick=20,
                params={"period_ticks": 4, "fail_ticks": 2, "failure_type": "MISSING"},
            )
        ],
        seed=42,
        enable_baseline_noise=True,
    )
    frames = sim.simulate_stream(snaps, dt_s=0.5)
    res = SILRunner().run_frames(frames, scenario_name="sensor_intermittent_sil", write_log=False)
    assert "FLT_005" in res.all_faults_seen()
    assert "FLT_005" in res.faults_recovered()
