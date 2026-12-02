"""Unit tests for Phase 3: Python Sensor Simulator."""

import numpy as np
import pytest

from simulator.engine_model import EngineSnapshot, EngineState
from simulator.sensor_simulator import (
    SENSOR_CHANNELS,
    ChannelNoiseConfig,
    SensorFaultMode,
    SensorFaultRule,
    SensorSimulator,
)


def _make_snapshot(tick: int, rpm: float = 1500.0, temp: float = 82.0) -> EngineSnapshot:
    return EngineSnapshot(
        tick=tick,
        time_s=tick * 0.5,
        state=EngineState.NORMAL_LOAD,
        rpm=rpm,
        coolant_temp_c=temp,
        oil_pressure_kpa=430.0,
        battery_voltage_v=27.6,
        load_pct=60.0,
    )


def test_normal_readings_and_reproducible_noise():
    sim1 = SensorSimulator(seed=123, enable_baseline_noise=True)
    sim2 = SensorSimulator(seed=123, enable_baseline_noise=True)
    snap = _make_snapshot(1)
    f1 = sim1.sample(snap)
    f2 = sim2.sample(snap)

    for ch in SENSOR_CHANNELS:
        assert f1.readings[ch].present is True
        assert f1.readings[ch].value == pytest.approx(f2.readings[ch].value)

    # Zero noise option returns exact ground truth
    sim_clean = SensorSimulator(enable_baseline_noise=False)
    f_clean = sim_clean.sample(snap)
    assert f_clean.readings["rpm"].value == 1500.0
    assert f_clean.readings["coolant_temp"].value == 82.0


def test_noise_mode_statistics():
    sim = SensorSimulator(
        noise_config=ChannelNoiseConfig(rpm=0.0, coolant_temp=0.0, oil_pressure=0.0, battery_voltage=0.0, load_pct=0.0),
        rules=[SensorFaultRule(channel="rpm", mode=SensorFaultMode.NOISE, start_tick=1, end_tick=500, params={"std_dev": 25.0})],
        seed=7,
        enable_baseline_noise=False,
    )
    vals = [sim.sample(_make_snapshot(t)).readings["rpm"].value for t in range(1, 501)]
    assert 15.0 < np.std(vals) < 35.0
    assert 1490.0 < np.mean(vals) < 1510.0


def test_drift_mode():
    sim = SensorSimulator(
        rules=[SensorFaultRule(channel="coolant_temp", mode=SensorFaultMode.DRIFT, start_tick=2, end_tick=6, params={"rate_per_tick": 2.5})],
        enable_baseline_noise=False,
    )
    assert sim.sample(_make_snapshot(1, temp=80.0)).readings["coolant_temp"].value == 80.0
    assert sim.sample(_make_snapshot(2, temp=80.0)).readings["coolant_temp"].value == 82.5
    assert sim.sample(_make_snapshot(4, temp=80.0)).readings["coolant_temp"].value == 87.5
    # After end_tick, returns to normal
    assert sim.sample(_make_snapshot(7, temp=80.0)).readings["coolant_temp"].value == 80.0


def test_missing_and_out_of_range_modes():
    sim = SensorSimulator(
        rules=[
            SensorFaultRule(channel="oil_pressure", mode=SensorFaultMode.MISSING, start_tick=2, end_tick=3),
            SensorFaultRule(channel="battery_voltage", mode=SensorFaultMode.OUT_OF_RANGE, start_tick=2, end_tick=3, params={"value": -5.0}),
        ],
        enable_baseline_noise=False,
    )
    f1 = sim.sample(_make_snapshot(1))
    assert f1.readings["oil_pressure"].present is True
    assert f1.readings["battery_voltage"].value == 27.6

    f2 = sim.sample(_make_snapshot(2))
    assert f2.readings["oil_pressure"].present is False
    assert f2.readings["oil_pressure"].value is None
    assert f2.readings["battery_voltage"].present is True
    assert f2.readings["battery_voltage"].value == -5.0


def test_stuck_sensor_mode():
    sim = SensorSimulator(
        rules=[SensorFaultRule(channel="coolant_temp", mode=SensorFaultMode.STUCK, start_tick=2, end_tick=4)],
        enable_baseline_noise=False,
    )
    # Tick 1 records last_valid = 80.0
    assert sim.sample(_make_snapshot(1, temp=80.0)).readings["coolant_temp"].value == 80.0
    # Even as true temp rises, stuck keeps 80.0
    assert sim.sample(_make_snapshot(2, temp=85.0)).readings["coolant_temp"].value == 80.0
    assert sim.sample(_make_snapshot(3, temp=92.0)).readings["coolant_temp"].value == 80.0
    assert sim.sample(_make_snapshot(4, temp=99.0)).readings["coolant_temp"].value == 80.0
    # Tick 5 recovers to true temp
    assert sim.sample(_make_snapshot(5, temp=101.0)).readings["coolant_temp"].value == 101.0


def test_intermittent_sensor_mode():
    sim = SensorSimulator(
        rules=[
            SensorFaultRule(
                channel="rpm",
                mode=SensorFaultMode.INTERMITTENT,
                start_tick=1,
                end_tick=6,
                params={"period_ticks": 3, "fail_ticks": 1, "failure_type": "MISSING"},
            )
        ],
        enable_baseline_noise=False,
    )
    presents = [sim.sample(_make_snapshot(t)).readings["rpm"].present for t in range(1, 7)]
    assert presents == [False, True, True, False, True, True]


def test_wire_dict_serialization():
    sim = SensorSimulator(enable_baseline_noise=False)
    wire = sim.sample(_make_snapshot(5), dt_s=0.5, clear_faults=True).to_wire_dict()
    assert wire["tick"] == 5
    assert wire["dt_ms"] == 500
    assert wire["clear_faults"] is True
    assert set(wire["sensors"].keys()) == set(SENSOR_CHANNELS)
    assert wire["sensors"]["rpm"] == {"value": 1500.0, "present": True}
