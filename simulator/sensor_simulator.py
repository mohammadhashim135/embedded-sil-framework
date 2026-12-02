"""Configurable sensor simulator with noise, drift, dropout, stuck, OOR, and intermittent modes."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional

import numpy as np

from simulator.engine_model import EngineSnapshot


SENSOR_CHANNELS = ("rpm", "coolant_temp", "oil_pressure", "battery_voltage", "load_pct")


class SensorFaultMode(str, Enum):
    """Supported sensor behavior and failure modes."""

    NORMAL = "NORMAL"
    NOISE = "NOISE"
    DRIFT = "DRIFT"
    MISSING = "MISSING"
    OUT_OF_RANGE = "OUT_OF_RANGE"
    STUCK = "STUCK"
    INTERMITTENT = "INTERMITTENT"


@dataclass
class ChannelNoiseConfig:
    """Baseline Gaussian measurement noise standard deviation per sensor channel."""

    rpm: float = 2.0
    coolant_temp: float = 0.15
    oil_pressure: float = 1.5
    battery_voltage: float = 0.03
    load_pct: float = 0.3

    def for_channel(self, channel: str) -> float:
        return float(getattr(self, channel))


@dataclass
class SensorFaultRule:
    """Time-windowed sensor fault injection rule for a specific channel."""

    channel: str
    mode: SensorFaultMode
    start_tick: int = 1
    end_tick: Optional[int] = None
    params: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.channel not in SENSOR_CHANNELS:
            raise ValueError(f"Unsupported sensor channel: {self.channel}")
        if isinstance(self.mode, str):
            self.mode = SensorFaultMode(self.mode)

    def is_active_at(self, tick: int) -> bool:
        if tick < self.start_tick:
            return False
        if self.end_tick is not None and tick > self.end_tick:
            return False
        return True

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SensorFaultRule":
        return cls(
            channel=str(data["channel"]),
            mode=SensorFaultMode(data["mode"]),
            start_tick=int(data.get("start_tick", 1)),
            end_tick=int(data["end_tick"]) if data.get("end_tick") is not None else None,
            params=dict(data.get("params", {})),
        )


@dataclass
class SensorReading:
    """Single simulated sensor channel output at a tick."""

    channel: str
    value: Optional[float]
    present: bool = True
    injected_mode: SensorFaultMode = SensorFaultMode.NORMAL

    def to_wire_dict(self) -> Dict[str, Any]:
        return {
            "value": round(self.value, 4) if (self.present and self.value is not None) else None,
            "present": self.present,
        }


@dataclass
class SensorFrame:
    """Complete multi-channel sensor packet sent to the embedded ECU."""

    tick: int
    dt_ms: int
    readings: Dict[str, SensorReading]
    clear_faults: bool = False

    def to_wire_dict(self) -> Dict[str, Any]:
        return {
            "tick": self.tick,
            "dt_ms": self.dt_ms,
            "clear_faults": self.clear_faults,
            "sensors": {ch: self.readings[ch].to_wire_dict() for ch in SENSOR_CHANNELS},
        }


class SensorSimulator:
    """Transforms true physical EngineSnapshots into realistic noisy/faulty sensor frames."""

    def __init__(
        self,
        noise_config: Optional[ChannelNoiseConfig] = None,
        rules: Optional[List[SensorFaultRule]] = None,
        seed: int = 42,
        enable_baseline_noise: bool = True,
    ) -> None:
        self.noise_config = noise_config or ChannelNoiseConfig()
        self.rules: List[SensorFaultRule] = list(rules or [])
        self.seed = seed
        self.enable_baseline_noise = enable_baseline_noise
        self._rng = np.random.default_rng(seed)
        self._stuck_values: Dict[str, float] = {}
        self._last_valid: Dict[str, float] = {}

    def reset(self) -> None:
        self._rng = np.random.default_rng(self.seed)
        self._stuck_values.clear()
        self._last_valid.clear()

    def add_rule(self, rule: SensorFaultRule) -> None:
        self.rules.append(rule)

    def _extract_true_values(self, snapshot: EngineSnapshot) -> Dict[str, float]:
        return {
            "rpm": snapshot.rpm,
            "coolant_temp": snapshot.coolant_temp_c,
            "oil_pressure": snapshot.oil_pressure_kpa,
            "battery_voltage": snapshot.battery_voltage_v,
            "load_pct": snapshot.load_pct,
        }

    def sample(
        self,
        snapshot: EngineSnapshot,
        dt_s: float = 0.5,
        clear_faults: bool = False,
    ) -> SensorFrame:
        """Generate a SensorFrame from an EngineSnapshot applying configured noise and fault rules."""
        true_vals = self._extract_true_values(snapshot)
        readings: Dict[str, SensorReading] = {}

        for ch in SENSOR_CHANNELS:
            true_val = true_vals[ch]
            val = true_val
            if self.enable_baseline_noise:
                sigma = self.noise_config.for_channel(ch)
                if sigma > 0.0:
                    # Keep true zero RPM/oil when engine is completely off unless faulted
                    if ch in ("rpm", "oil_pressure", "load_pct") and true_val == 0.0:
                        val = 0.0
                    else:
                        val = true_val + float(self._rng.normal(0.0, sigma))

            # Clamp baseline physical noise away from spurious negative RPM/oil/load
            if ch in ("rpm", "oil_pressure", "load_pct"):
                val = max(0.0, val)

            present = True
            active_mode = SensorFaultMode.NORMAL

            for rule in self.rules:
                if rule.channel != ch or not rule.is_active_at(snapshot.tick):
                    continue

                active_mode = rule.mode
                if rule.mode == SensorFaultMode.NOISE:
                    extra_sigma = float(rule.params.get("std_dev", 15.0))
                    val = true_val + float(self._rng.normal(0.0, extra_sigma))
                elif rule.mode == SensorFaultMode.DRIFT:
                    rate_per_tick = float(rule.params.get("rate_per_tick", 0.5))
                    elapsed_ticks = snapshot.tick - rule.start_tick + 1
                    val = val + rate_per_tick * elapsed_ticks
                elif rule.mode == SensorFaultMode.MISSING:
                    present = False
                    val = None
                elif rule.mode == SensorFaultMode.OUT_OF_RANGE:
                    val = float(rule.params.get("value", 9999.0))
                    present = True
                elif rule.mode == SensorFaultMode.STUCK:
                    if ch not in self._stuck_values:
                        if "value" in rule.params:
                            self._stuck_values[ch] = float(rule.params["value"])
                        else:
                            self._stuck_values[ch] = self._last_valid.get(ch, true_val)
                    val = self._stuck_values[ch]
                    present = True
                elif rule.mode == SensorFaultMode.INTERMITTENT:
                    period = max(2, int(rule.params.get("period_ticks", 4)))
                    fail_ticks = max(1, int(rule.params.get("fail_ticks", 2)))
                    phase = (snapshot.tick - rule.start_tick) % period
                    if phase < fail_ticks:
                        failure_type = str(rule.params.get("failure_type", "MISSING"))
                        if failure_type == "OUT_OF_RANGE":
                            val = float(rule.params.get("value", -999.0))
                        else:
                            present = False
                            val = None

            # Clear cached stuck value once outside a stuck rule
            if active_mode != SensorFaultMode.STUCK and ch in self._stuck_values:
                del self._stuck_values[ch]

            if present and val is not None:
                self._last_valid[ch] = val

            readings[ch] = SensorReading(
                channel=ch,
                value=val,
                present=present,
                injected_mode=active_mode,
            )

        return SensorFrame(
            tick=snapshot.tick,
            dt_ms=int(round(dt_s * 1000.0)),
            readings=readings,
            clear_faults=clear_faults,
        )

    def simulate_stream(
        self,
        snapshots: List[EngineSnapshot],
        dt_s: float = 0.5,
        clear_fault_ticks: Optional[set[int]] = None,
    ) -> List[SensorFrame]:
        """Convert a full sequence of EngineSnapshots into SensorFrames."""
        clear_ticks = clear_fault_ticks or set()
        return [
            self.sample(snap, dt_s=dt_s, clear_faults=(snap.tick in clear_ticks))
            for snap in snapshots
        ]
