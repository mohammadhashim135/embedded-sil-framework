"""SIL output validation against expected scenario behavior."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List

from sil.runner import SILRunResult


@dataclass
class ValidationReport:
    """Result of validating a SILRunResult against expected assertions."""

    scenario_name: str
    passed: bool
    errors: List[str] = field(default_factory=list)
    faults_seen: List[str] = field(default_factory=list)
    faults_recovered: List[str] = field(default_factory=list)
    states_visited: List[str] = field(default_factory=list)
    final_health: str = ""
    duration_ms: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "scenario_name": self.scenario_name,
            "passed": self.passed,
            "errors": self.errors,
            "faults_seen": self.faults_seen,
            "faults_recovered": self.faults_recovered,
            "states_visited": self.states_visited,
            "final_health": self.final_health,
            "duration_ms": self.duration_ms,
        }


class SILValidator:
    """Compares actual compiled C ECU outputs against expected scenario criteria."""

    @staticmethod
    def validate(result: SILRunResult, expected: Dict[str, Any]) -> ValidationReport:
        errors: List[str] = []
        if len(result.ecu_outputs) != len(result.sensor_frames):
            errors.append(
                f"Output frame count mismatch: expected {len(result.sensor_frames)}, got {len(result.ecu_outputs)}"
            )

        seen = result.all_faults_seen()
        recovered = result.faults_recovered()
        states = result.states_visited()
        final_health = result.ecu_outputs[-1].health if result.ecu_outputs else "UNKNOWN"

        for fid in expected.get("expect_faults", []):
            if fid not in seen:
                errors.append(f"Expected fault {fid} was never raised (seen: {sorted(seen)})")

        for fid in expected.get("forbid_faults", []):
            if fid in seen:
                errors.append(f"Forbidden fault {fid} was unexpectedly raised")

        for fid in expected.get("expect_recovered", []):
            if fid not in recovered:
                errors.append(
                    f"Expected fault {fid} to recover before scenario end (recovered: {sorted(recovered)})"
                )

        for st in expected.get("expected_states_visited", []):
            if st not in states:
                errors.append(f"Expected engine state '{st}' was never entered (visited: {states})")

        expected_final_health = expected.get("final_health")
        if expected_final_health and final_health != expected_final_health:
            errors.append(
                f"Final health mismatch: expected '{expected_final_health}', got '{final_health}'"
            )

        return ValidationReport(
            scenario_name=result.scenario_name,
            passed=(len(errors) == 0),
            errors=errors,
            faults_seen=sorted(seen),
            faults_recovered=sorted(recovered),
            states_visited=states,
            final_health=final_health,
            duration_ms=result.duration_ms,
        )
