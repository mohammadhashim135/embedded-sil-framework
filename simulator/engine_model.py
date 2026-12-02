"""Physics-inspired diesel power-generation engine plant model."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional


class EngineState(str, Enum):
    """Valid operating states for the simulated diesel generator engine."""

    OFF = "OFF"
    STARTING = "STARTING"
    IDLE = "IDLE"
    NORMAL_LOAD = "NORMAL_LOAD"
    HIGH_LOAD = "HIGH_LOAD"
    SHUTDOWN = "SHUTDOWN"


@dataclass
class EngineConfig:
    """Configurable nominal parameters and dynamics for the diesel engine."""

    nominal_rpm: float = 1500.0
    idle_rpm: float = 750.0
    crank_rpm: float = 320.0
    ambient_temp_c: float = 25.0
    nominal_battery_v: float = 25.2
    charging_battery_v: float = 27.6
    crank_battery_v: float = 20.8
    max_rpm_slew_up: float = 450.0      # RPM/s
    max_rpm_slew_down: float = 260.0    # RPM/s
    max_load_slew: float = 30.0         # %/s
    thermal_tau_heat_s: float = 18.0    # Thermal time constant while heating
    thermal_tau_cool_s: float = 35.0    # Thermal time constant while cooling
    oil_tau_s: float = 0.7              # Oil pressure hydraulic lag
    voltage_tau_s: float = 0.8          # Electrical bus settling lag


@dataclass
class PlantDisturbances:
    """Optional physical disturbances applied smoothly by the plant model."""

    cooling_efficiency: float = 1.0       # < 1.0 causes coolant overheat (e.g. 0.4)
    oil_pump_efficiency: float = 1.0      # < 1.0 causes low oil pressure (e.g. 0.3)
    alternator_healthy: bool = True       # False disables alternator charging
    battery_drain_v: float = 0.0          # Additional battery discharge offset (V)
    overspeed_offset_rpm: float = 0.0     # Governor malfunction offset (RPM)
    load_override_pct: Optional[float] = None  # Force abnormal load (e.g. >100% or load in IDLE)


@dataclass
class EngineSnapshot:
    """True physical state of the diesel engine at a single simulation step."""

    tick: int
    time_s: float
    state: EngineState
    rpm: float
    coolant_temp_c: float
    oil_pressure_kpa: float
    battery_voltage_v: float
    load_pct: float

    def to_dict(self) -> Dict[str, object]:
        return {
            "tick": self.tick,
            "time_s": round(self.time_s, 3),
            "state": self.state.value,
            "rpm": round(self.rpm, 3),
            "coolant_temp_c": round(self.coolant_temp_c, 3),
            "oil_pressure_kpa": round(self.oil_pressure_kpa, 3),
            "battery_voltage_v": round(self.battery_voltage_v, 3),
            "load_pct": round(self.load_pct, 3),
        }


def _slew_toward(current: float, target: float, max_up: float, max_down: float, dt_s: float) -> float:
    """Move current smoothly toward target without exceeding per-second slew limits."""
    delta = target - current
    max_step = (max_up if delta >= 0.0 else max_down) * dt_s
    if abs(delta) <= max_step:
        return target
    return current + (max_step if delta > 0.0 else -max_step)


def _first_order_lag(current: float, target: float, tau_s: float, dt_s: float) -> float:
    """Discrete first-order exponential approach toward target."""
    if tau_s <= 0.0 or dt_s >= tau_s * 10.0:
        return target
    alpha = dt_s / (tau_s + dt_s)
    return current + alpha * (target - current)


class DieselEngineModel:
    """Continuous-time discrete-step diesel power generation plant simulator."""

    def __init__(self, config: Optional[EngineConfig] = None) -> None:
        self.config = config or EngineConfig()
        self.state: EngineState = EngineState.OFF
        self.disturbances: PlantDisturbances = PlantDisturbances()
        self.tick: int = 0
        self.time_s: float = 0.0

        # Physical state variables
        self.rpm: float = 0.0
        self.coolant_temp_c: float = self.config.ambient_temp_c
        self.oil_pressure_kpa: float = 0.0
        self.battery_voltage_v: float = self.config.nominal_battery_v
        self.load_pct: float = 0.0

        self._target_load_pct: float = 0.0
        self.history: List[EngineSnapshot] = []

    def reset(self) -> None:
        """Reset engine back to cold OFF state."""
        self.state = EngineState.OFF
        self.disturbances = PlantDisturbances()
        self.tick = 0
        self.time_s = 0.0
        self.rpm = 0.0
        self.coolant_temp_c = self.config.ambient_temp_c
        self.oil_pressure_kpa = 0.0
        self.battery_voltage_v = self.config.nominal_battery_v
        self.load_pct = 0.0
        self._target_load_pct = 0.0
        self.history.clear()

    def set_operating_command(
        self,
        state: EngineState,
        target_load_pct: Optional[float] = None,
        disturbances: Optional[PlantDisturbances] = None,
    ) -> None:
        """Update commanded operating state, load setpoint, and physical disturbances."""
        self.state = state
        if disturbances is not None:
            self.disturbances = disturbances

        if target_load_pct is not None:
            self._target_load_pct = max(0.0, float(target_load_pct))
        else:
            self._target_load_pct = self._default_load_for_state(state)

    def _default_load_for_state(self, state: EngineState) -> float:
        if state in (EngineState.OFF, EngineState.STARTING, EngineState.IDLE, EngineState.SHUTDOWN):
            return 0.0
        if state == EngineState.NORMAL_LOAD:
            return 55.0
        if state == EngineState.HIGH_LOAD:
            return 88.0
        return 0.0

    def _target_rpm_for_state(self) -> float:
        base_map = {
            EngineState.OFF: 0.0,
            EngineState.STARTING: self.config.crank_rpm,
            EngineState.IDLE: self.config.idle_rpm,
            EngineState.NORMAL_LOAD: self.config.nominal_rpm,
            EngineState.HIGH_LOAD: self.config.nominal_rpm,
            EngineState.SHUTDOWN: 0.0,
        }
        target = base_map[self.state]
        if self.state in (EngineState.IDLE, EngineState.NORMAL_LOAD, EngineState.HIGH_LOAD):
            target += self.disturbances.overspeed_offset_rpm
        return max(0.0, target)

    def step(self, dt_s: float = 0.5) -> EngineSnapshot:
        """Advance engine physics by dt_s seconds and return true physical snapshot."""
        if dt_s <= 0.0:
            raise ValueError(f"dt_s must be positive, got {dt_s}")

        # 1. Determine effective load target and ramp gradually
        effective_load_target = (
            self.disturbances.load_override_pct
            if self.disturbances.load_override_pct is not None
            else self._target_load_pct
        )
        if self.state in (EngineState.OFF, EngineState.SHUTDOWN) and self.disturbances.load_override_pct is None:
            effective_load_target = 0.0

        prev_load = self.load_pct
        self.load_pct = _slew_toward(
            self.load_pct,
            max(0.0, effective_load_target),
            self.config.max_load_slew,
            self.config.max_load_slew * 1.5,
            dt_s,
        )
        load_delta = self.load_pct - prev_load

        # 2. Governor RPM dynamics with transient load droop
        target_rpm = self._target_rpm_for_state()
        droop_rpm = -load_delta * 2.2 if self.state in (EngineState.NORMAL_LOAD, EngineState.HIGH_LOAD) else 0.0
        self.rpm = _slew_toward(
            self.rpm,
            max(0.0, target_rpm + droop_rpm),
            self.config.max_rpm_slew_up,
            self.config.max_rpm_slew_down,
            dt_s,
        )

        # 3. Coolant temperature thermal inertia
        if self.rpm < 50.0:
            eq_temp = self.config.ambient_temp_c
        else:
            rpm_ratio = min(1.3, self.rpm / self.config.nominal_rpm)
            cooling_eff = max(0.2, self.disturbances.cooling_efficiency)
            heat_rise = (42.0 * rpm_ratio + 0.34 * self.load_pct) / cooling_eff
            eq_temp = self.config.ambient_temp_c + heat_rise

        tau_temp = (
            self.config.thermal_tau_heat_s
            if eq_temp >= self.coolant_temp_c
            else self.config.thermal_tau_cool_s
        )
        self.coolant_temp_c = _first_order_lag(self.coolant_temp_c, eq_temp, tau_temp, dt_s)

        # 4. Oil pressure coupled to RPM, oil viscosity, and pump efficiency
        if self.rpm < 30.0:
            target_oil = 0.0
        else:
            rpm_factor = min(1.25, self.rpm / self.config.nominal_rpm)
            # Slightly higher pressure when oil is cold, nominal around 80°C
            viscosity_factor = max(0.85, 1.15 - 0.003 * max(0.0, self.coolant_temp_c - 25.0))
            base_oil = (140.0 + 320.0 * rpm_factor) * viscosity_factor
            target_oil = max(0.0, base_oil * max(0.0, self.disturbances.oil_pump_efficiency))
        self.oil_pressure_kpa = _first_order_lag(self.oil_pressure_kpa, target_oil, self.config.oil_tau_s, dt_s)

        # 5. Battery / alternator bus voltage
        if self.state == EngineState.STARTING:
            target_batt = self.config.crank_battery_v
        elif self.rpm >= 600.0 and self.disturbances.alternator_healthy:
            target_batt = self.config.charging_battery_v
        else:
            target_batt = self.config.nominal_battery_v

        target_batt = max(0.0, target_batt - self.disturbances.battery_drain_v)
        self.battery_voltage_v = _first_order_lag(
            self.battery_voltage_v, target_batt, self.config.voltage_tau_s, dt_s
        )

        self.tick += 1
        self.time_s += dt_s

        snap = EngineSnapshot(
            tick=self.tick,
            time_s=self.time_s,
            state=self.state,
            rpm=self.rpm,
            coolant_temp_c=self.coolant_temp_c,
            oil_pressure_kpa=self.oil_pressure_kpa,
            battery_voltage_v=self.battery_voltage_v,
            load_pct=self.load_pct,
        )
        self.history.append(snap)
        return snap
