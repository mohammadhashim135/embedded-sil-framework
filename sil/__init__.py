"""Software-in-the-Loop (SIL) build, execution, and validation framework."""

from sil.compiler import build_c_tests, ensure_compiled
from sil.runner import ECUTickOutput, SILRunResult, SILRunner
from sil.validator import SILValidator, ValidationReport

__all__ = [
    "ensure_compiled",
    "build_c_tests",
    "ECUTickOutput",
    "SILRunResult",
    "SILRunner",
    "SILValidator",
    "ValidationReport",
]
