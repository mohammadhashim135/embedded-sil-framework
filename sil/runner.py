"""SIL Runner: executes the real compiled C binary and bridges simulated sensor frames."""

from __future__ import annotations

import json
import selectors
import subprocess
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

from simulator.engine_model import EngineConfig, EngineSnapshot
from simulator.profiles import OperatingProfile
from simulator.sensor_simulator import SensorFaultRule, SensorFrame, SensorSimulator
from sil.compiler import PROJECT_ROOT, ensure_compiled


@dataclass
class ECUTickOutput:
    """Structured output returned by the compiled embedded C executable for one tick."""

    tick: int
    state: str
    health: str
    warning: bool
    shutdown_requested: bool
    filtered: Dict[str, float]
    sensor_health: Dict[str, str]
    active_faults: List[Dict[str, Any]]
    fault_count: int
    raw_json: Dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_json_dict(cls, data: Dict[str, Any]) -> "ECUTickOutput":
        return cls(
            tick=int(data["tick"]),
            state=str(data["state"]),
            health=str(data["health"]),
            warning=bool(data["warning"]),
            shutdown_requested=bool(data["shutdown_requested"]),
            filtered={k: float(v) for k, v in data["filtered"].items()},
            sensor_health={k: str(v) for k, v in data["sensor_health"].items()},
            active_faults=list(data.get("active_faults", [])),
            fault_count=int(data.get("fault_count", 0)),
            raw_json=data,
        )

    @property
    def active_fault_ids(self) -> Set[str]:
        return {str(f["id"]) for f in self.active_faults}


@dataclass
class SILRunResult:
    """Complete record of a compiled-binary SIL execution."""

    scenario_name: str
    binary_path: Path
    config_path: Optional[Path]
    plant_snapshots: List[EngineSnapshot]
    sensor_frames: List[SensorFrame]
    ecu_outputs: List[ECUTickOutput]
    duration_ms: float
    exit_code: int
    stderr: str
    log_path: Optional[Path] = None

    def all_faults_seen(self) -> Set[str]:
        seen: Set[str] = set()
        for out in self.ecu_outputs:
            seen.update(out.active_fault_ids)
        return seen

    def faults_recovered(self) -> Set[str]:
        """Fault IDs that were active at some point and cleared before the final tick."""
        if not self.ecu_outputs:
            return set()
        seen = self.all_faults_seen()
        final_active = self.ecu_outputs[-1].active_fault_ids
        return seen - final_active

    def states_visited(self) -> List[str]:
        visited: List[str] = []
        for out in self.ecu_outputs:
            if not visited or visited[-1] != out.state:
                visited.append(out.state)
        return visited


class SILRunner:
    """Executes the compiled C binary in a subprocess and captures live NDJSON telemetry."""

    def __init__(
        self,
        binary_path: Optional[Path] = None,
        config_path: Optional[Path] = None,
        log_dir: Optional[Path] = None,
        auto_compile: bool = True,
    ) -> None:
        if binary_path is not None:
            self.binary_path = Path(binary_path)
        elif auto_compile:
            self.binary_path = ensure_compiled()
        else:
            self.binary_path = PROJECT_ROOT / "build" / "diesel_ecu"

        default_cfg = PROJECT_ROOT / "config" / "thresholds.json"
        self.config_path = Path(config_path) if config_path else (default_cfg if default_cfg.exists() else None)
        self.log_dir = Path(log_dir) if log_dir else (PROJECT_ROOT / "logs")

    def _build_cmd(self) -> List[str]:
        cmd = [str(self.binary_path)]
        if self.config_path is not None:
            cmd.extend(["--config", str(self.config_path)])
        return cmd

    def run_raw_lines(self, raw_lines: List[str], timeout_s: float = 5.0) -> List[Dict[str, Any]]:
        """Send arbitrary raw lines to the compiled C binary and parse JSON responses."""
        if not self.binary_path.exists():
            raise FileNotFoundError(f"Compiled binary not found: {self.binary_path}")

        payload = "\n".join(raw_lines) + ("\n" if raw_lines else "")
        proc = subprocess.run(
            self._build_cmd(),
            input=payload,
            capture_output=True,
            text=True,
            timeout=timeout_s,
            check=False,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"diesel_ecu exited with code {proc.returncode}: {proc.stderr}")

        parsed: List[Dict[str, Any]] = []
        for line in proc.stdout.splitlines():
            line = line.strip()
            if line:
                parsed.append(json.loads(line))
        return parsed

    def run_frames(
        self,
        frames: List[SensorFrame],
        scenario_name: str = "custom",
        plant_snapshots: Optional[List[EngineSnapshot]] = None,
        per_line_timeout_s: float = 2.0,
        write_log: bool = True,
    ) -> SILRunResult:
        """Stream SensorFrames over stdin to the real compiled C process and capture outputs."""
        if not self.binary_path.exists():
            raise FileNotFoundError(f"Compiled binary not found: {self.binary_path}")

        start_t = time.perf_counter()
        proc = subprocess.Popen(
            self._build_cmd(),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1,
        )
        assert proc.stdin is not None and proc.stdout is not None and proc.stderr is not None

        sel = selectors.DefaultSelector()
        sel.register(proc.stdout, selectors.EVENT_READ)

        ecu_outputs: List[ECUTickOutput] = []
        log_entries: List[str] = []

        try:
            for frame in frames:
                wire_str = json.dumps(frame.to_wire_dict(), separators=(",", ":"))
                proc.stdin.write(wire_str + "\n")
                proc.stdin.flush()

                events = sel.select(timeout=per_line_timeout_s)
                if not events:
                    proc.kill()
                    raise TimeoutError(
                        f"Timed out waiting for diesel_ecu response on tick {frame.tick}"
                    )

                resp_line = proc.stdout.readline()
                if not resp_line:
                    stderr_rem = proc.stderr.read()
                    raise RuntimeError(
                        f"diesel_ecu closed stdout unexpectedly at tick {frame.tick}: {stderr_rem}"
                    )

                resp_data = json.loads(resp_line)
                if "error" in resp_data:
                    raise RuntimeError(f"diesel_ecu returned error at tick {frame.tick}: {resp_data}")

                ecu_outputs.append(ECUTickOutput.from_json_dict(resp_data))
                log_entries.append(f"TX: {wire_str}")
                log_entries.append(f"RX: {resp_line.strip()}")

            proc.stdin.close()
            exit_code = proc.wait(timeout=5.0)
            stderr_out = proc.stderr.read()
        finally:
            sel.close()
            if proc.poll() is None:
                proc.kill()
                proc.wait()

        elapsed_ms = (time.perf_counter() - start_t) * 1000.0
        if exit_code != 0:
            raise RuntimeError(f"diesel_ecu exited with status {exit_code}: {stderr_out}")

        log_path: Optional[Path] = None
        if write_log:
            self.log_dir.mkdir(parents=True, exist_ok=True)
            ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            safe_name = "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in scenario_name)
            log_path = self.log_dir / f"sil_{safe_name}_{ts}.log"
            log_path.write_text("\n".join(log_entries) + "\n", encoding="utf-8")

        return SILRunResult(
            scenario_name=scenario_name,
            binary_path=self.binary_path,
            config_path=self.config_path,
            plant_snapshots=list(plant_snapshots or []),
            sensor_frames=list(frames),
            ecu_outputs=ecu_outputs,
            duration_ms=round(elapsed_ms, 3),
            exit_code=exit_code,
            stderr=stderr_out,
            log_path=log_path,
        )

    def run_profile(
        self,
        profile: OperatingProfile,
        engine_config: Optional[EngineConfig] = None,
        seed: int = 42,
        enable_baseline_noise: bool = True,
        clear_fault_ticks: Optional[Set[int]] = None,
        write_log: bool = True,
    ) -> SILRunResult:
        """Simulate an OperatingProfile through SensorSimulator and execute on diesel_ecu."""
        snapshots = profile.run(config=engine_config)
        rules = [SensorFaultRule.from_dict(r) for r in profile.sensor_faults]
        sim = SensorSimulator(
            rules=rules,
            seed=seed,
            enable_baseline_noise=enable_baseline_noise,
        )
        frames = sim.simulate_stream(
            snapshots,
            dt_s=profile.dt_s,
            clear_fault_ticks=clear_fault_ticks,
        )
        return self.run_frames(
            frames=frames,
            scenario_name=profile.name,
            plant_snapshots=snapshots,
            write_log=write_log,
        )
