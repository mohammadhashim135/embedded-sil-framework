"""Configurable operating profiles and scenario loader for the diesel engine."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from simulator.engine_model import DieselEngineModel, EngineConfig, EngineSnapshot, EngineState, PlantDisturbances


@dataclass
class ProfileSegment:
    """Single time-bounded operating phase within an engine profile."""

    duration_s: float
    state: EngineState
    target_load_pct: Optional[float] = None
    disturbances: PlantDisturbances = field(default_factory=PlantDisturbances)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ProfileSegment":
        dist_raw = data.get("disturbances", {})
        dist = PlantDisturbances(
            cooling_efficiency=float(dist_raw.get("cooling_efficiency", 1.0)),
            oil_pump_efficiency=float(dist_raw.get("oil_pump_efficiency", 1.0)),
            alternator_healthy=bool(dist_raw.get("alternator_healthy", True)),
            battery_drain_v=float(dist_raw.get("battery_drain_v", 0.0)),
            overspeed_offset_rpm=float(dist_raw.get("overspeed_offset_rpm", 0.0)),
            load_override_pct=(
                float(dist_raw["load_override_pct"])
                if dist_raw.get("load_override_pct") is not None
                else None
            ),
        )
        return cls(
            duration_s=float(data["duration_s"]),
            state=EngineState(data["state"]),
            target_load_pct=(
                float(data["target_load_pct"]) if data.get("target_load_pct") is not None else None
            ),
            disturbances=dist,
        )


@dataclass
class OperatingProfile:
    """Ordered sequence of operating segments representing a complete engine run."""

    name: str
    description: str
    dt_s: float = 0.5
    segments: List[ProfileSegment] = field(default_factory=list)
    sensor_faults: List[Dict[str, Any]] = field(default_factory=list)
    expected: Dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, name: str, data: Dict[str, Any]) -> "OperatingProfile":
        return cls(
            name=name,
            description=str(data.get("description", "")),
            dt_s=float(data.get("dt_s", 0.5)),
            segments=[ProfileSegment.from_dict(s) for s in data.get("segments", [])],
            sensor_faults=list(data.get("sensor_faults", [])),
            expected=dict(data.get("expected", {})),
        )

    def run(self, config: Optional[EngineConfig] = None) -> List[EngineSnapshot]:
        """Execute this profile on a fresh DieselEngineModel and return all snapshots."""
        model = DieselEngineModel(config=config)
        snapshots: List[EngineSnapshot] = []
        for seg in self.segments:
            model.set_operating_command(
                state=seg.state,
                target_load_pct=seg.target_load_pct,
                disturbances=seg.disturbances,
            )
            steps = max(1, int(round(seg.duration_s / self.dt_s)))
            for _ in range(steps):
                snapshots.append(model.step(dt_s=self.dt_s))
        return snapshots


def load_scenarios(path: str | Path) -> Dict[str, OperatingProfile]:
    """Load named engine operating and fault scenarios from JSON."""
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    return {
        name: OperatingProfile.from_dict(name, spec)
        for name, spec in raw.get("scenarios", {}).items()
    }
