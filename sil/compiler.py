"""Compiler integration for building the embedded C binary via GCC / Make / CMake."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Optional


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _latest_source_mtime(root: Path) -> float:
    files = list((root / "embedded" / "include").glob("*.h")) + list(
        (root / "embedded" / "src").glob("*.c")
    )
    for build_file in ("Makefile", "CMakeLists.txt"):
        p = root / build_file
        if p.exists():
            files.append(p)
    return max((f.stat().st_mtime for f in files), default=0.0)


def ensure_compiled(
    project_root: Optional[Path] = None,
    force: bool = False,
) -> Path:
    """Compile the embedded C diesel_ecu executable using GCC and return its path."""
    root = Path(project_root) if project_root else PROJECT_ROOT
    target = root / "build" / "diesel_ecu"

    if not force and target.exists() and target.stat().st_mtime >= _latest_source_mtime(root):
        return target

    build_dir = root / "build"
    build_dir.mkdir(parents=True, exist_ok=True)

    if shutil.which("make") and (root / "Makefile").exists():
        cmd = ["make", "clean", "all"] if force else ["make", "all"]
        proc = subprocess.run(cmd, cwd=root, capture_output=True, text=True, check=False)
        if proc.returncode != 0:
            raise RuntimeError(
                f"Embedded C compilation failed (make):\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
            )
    else:
        # Direct GCC fallback if make is absent
        c_sources = sorted(str(p) for p in (root / "embedded" / "src").glob("*.c"))
        cmd = [
            "gcc",
            "-std=c11",
            "-O2",
            "-Wall",
            "-Wextra",
            "-Werror",
            "-pedantic",
            f"-I{root / 'embedded' / 'include'}",
            *c_sources,
            "-o",
            str(target),
            "-lm",
        ]
        proc = subprocess.run(cmd, cwd=root, capture_output=True, text=True, check=False)
        if proc.returncode != 0:
            raise RuntimeError(
                f"Embedded C compilation failed (gcc):\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
            )

    if not target.exists():
        raise RuntimeError(f"Expected compiled binary missing at {target}")
    return target


def build_c_tests(project_root: Optional[Path] = None) -> Path:
    """Compile and return path to the C/C++ module unit test executable."""
    root = Path(project_root) if project_root else PROJECT_ROOT
    proc = subprocess.run(
        ["make", "test"],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"C/C++ unit test build/run failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )
    return root / "build" / "test_c_units"
