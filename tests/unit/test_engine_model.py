"""Unit tests for Phase 2: Diesel Engine Plant Simulation."""

from pathlib import Path
import pytest

from simulator.engine_model import DieselEngineModel, EngineConfig, EngineState, PlantDisturbances
from simulator.profiles import load_scenarios


SCENARIOS_PATH = Path(__file__).resolve().parents[2] / "config" / "scenarios.json"


def test_initial_cold_off_state():
    engine = DieselEngineModel()
    assert engine.state == EngineState.OFF
    assert engine.rpm == 0.0
    assert engine.oil_pressure_kpa == 0.0
    assert engine.load_pct == 0.0
    assert engine.coolant_temp_c == engine.config.ambient_temp_c
    assert engine.battery_voltage_v == engine.config.nominal_battery_v


def test_gradual_transitions_no_instantaneous_jumps():
    engine = DieselEngineModel()
    dt = 0.5
    engine.set_operating_command(EngineState.STARTING)
    s1 = engine.step(dt_s=dt)
    # RPM cannot jump instantaneously from 0 to 1500
    assert 0.0 < s1.rpm <= engine.config.crank_rpm
    assert s1.battery_voltage_v < engine.config.nominal_battery_v  # Cranking sag

    engine.set_operating_command(EngineState.NORMAL_LOAD, target_load_pct=60.0)
    prev = s1
    for _ in range(25):
        curr = engine.step(dt_s=dt)
        assert abs(curr.rpm - prev.rpm) <= engine.config.max_rpm_slew_up * dt + 1e-6
        assert abs(curr.load_pct - prev.load_pct) <= engine.config.max_load_slew * dt * 1.5 + 1e-6
        prev = curr

    # Should settle near nominal 1500 RPM and 60% load
    assert 1450.0 <= prev.rpm <= 1550.0
    assert 58.0 <= prev.load_pct <= 62.0
    assert prev.oil_pressure_kpa > 300.0
    assert prev.coolant_temp_c > engine.config.ambient_temp_c
    assert prev.battery_voltage_v > 26.5


def test_all_six_operating_states_supported():
    engine = DieselEngineModel()
    visited = []
    for state in [
        EngineState.OFF,
        EngineState.STARTING,
        EngineState.IDLE,
        EngineState.NORMAL_LOAD,
        EngineState.HIGH_LOAD,
        EngineState.SHUTDOWN,
    ]:
        engine.set_operating_command(state)
        for _ in range(10):
            snap = engine.step(dt_s=0.5)
        visited.append(snap.state)

    assert visited == [
        EngineState.OFF,
        EngineState.STARTING,
        EngineState.IDLE,
        EngineState.NORMAL_LOAD,
        EngineState.HIGH_LOAD,
        EngineState.SHUTDOWN,
    ]
    # After shutdown, RPM and load should decrease toward zero
    assert engine.rpm < 300.0
    assert engine.load_pct == 0.0


def test_disturbances_produce_expected_physical_effects():
    engine = DieselEngineModel()
    engine.set_operating_command(
        EngineState.HIGH_LOAD,
        target_load_pct=90.0,
        disturbances=PlantDisturbances(cooling_efficiency=0.35),
    )
    for _ in range(60):
        snap = engine.step(dt_s=0.5)
    assert snap.coolant_temp_c > 105.0

    engine.reset()
    engine.set_operating_command(
        EngineState.NORMAL_LOAD,
        target_load_pct=50.0,
        disturbances=PlantDisturbances(oil_pump_efficiency=0.2),
    )
    for _ in range(20):
        snap = engine.step(dt_s=0.5)
    assert snap.oil_pressure_kpa < 120.0


def test_load_nominal_scenario_profile():
    scenarios = load_scenarios(SCENARIOS_PATH)
    assert "nominal_lifecycle" in scenarios
    snaps = scenarios["nominal_lifecycle"].run()
    assert len(snaps) == 92
    states_seen = {s.state for s in snaps}
    assert states_seen == set(EngineState)


def test_invalid_dt_raises():
    engine = DieselEngineModel()
    with pytest.raises(ValueError):
        engine.step(dt_s=0.0)
