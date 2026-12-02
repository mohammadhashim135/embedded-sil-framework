# Diesel Engine Monitoring & Embedded Software SIL Testing Framework

A local, hardware-free **Software-in-the-Loop (SIL)** verification framework for embedded diesel power-generation monitoring software. A physics-inspired Python engine simulator and configurable fault-injecting sensor simulator stream live NDJSON telemetry over OS pipes (`stdin`/`stdout`) into a **real compiled C11 embedded ECU application (`diesel_ecu`)**, validated automatically with `pytest`, `pytest-html`, C/C++ unit tests, GitHub Actions CI, and an interactive **Streamlit dashboard**.

---

## Key Features

- **Diesel Generator Plant Model (`simulator/engine_model.py`)**: Simulates `RPM`, `coolant_temp_c`, `oil_pressure_kpa`, `battery_voltage_v`, and `load_pct` across `OFF`, `STARTING`, `IDLE`, `NORMAL_LOAD`, `HIGH_LOAD`, and `SHUTDOWN` with smooth slew-rate limits, thermal inertia, hydraulic oil lag, governor droop, and cranking voltage sag.
- **Configurable Sensor Simulator (`simulator/sensor_simulator.py`)**: Supports `NORMAL`, `NOISE` (NumPy Gaussian), `DRIFT`, `MISSING`, `OUT_OF_RANGE`, `STUCK`, and `INTERMITTENT` modes per channel and tick window.
- **Modular Embedded C11 Application (`embedded/`)**:
  - `sensor_interface.c`: Range checks, disconnection detection, stuck-sensor monitoring, EMA smoothing.
  - `state_manager.c`: 6-state operating FSM with hysteresis and sensor-dropout safe hold.
  - `fault_manager.c`: 8 configurable faults (`FLT_001`–`FLT_008`) with detection debounce, severity escalation, recovery hysteresis, and explicit clearing.
  - `engine_monitor.c`: Deterministic tick orchestration and health classification (`HEALTHY`, `DEGRADED`, `WARNING`, `CRITICAL`).
  - `sil_protocol.c` & `main.c`: Zero-dependency NDJSON protocol adapter and CLI (`--config`, `--version`).
- **Real Subprocess SIL Execution (`sil/`)**: Compiles the C binary via GCC/Make/CMake and executes it as an isolated subprocess (`subprocess.Popen`) with per-tick assertions and raw TX/RX logging.
- **Automated Testing & Reporting (`tests/`, `reports/`)**: Unit, integration, SIL scenario, boundary-value, negative, sensor-failure, state-transition, and regression tests generating `reports/test_report.html` and `reports/sil_summary.json`.
- **Interactive Streamlit Dashboard (`dashboard/app.py`)**: Run scenarios, inject ad-hoc sensor faults, inspect tick-by-tick telemetry and active faults, and view `pytest` summaries.

---

## Architecture Overview

See [docs/architecture.md](docs/architecture.md) for the full Mermaid system diagram, module breakdown, and **SIL vs. physical HIL testing** comparison.

---

## Project Structure

```text
embedded-sil-framework/
├── embedded/
│   ├── include/          # C headers (engine_types, sensor_interface, state_manager, fault_manager, engine_monitor, sil_protocol)
│   └── src/              # Modular C11 implementation + thin main.c
├── simulator/            # Diesel engine plant model, sensor simulator, scenario profiles
├── sil/                  # GCC compiler wrapper, subprocess SIL runner, output validator
├── tests/
│   ├── unit/             # Python unit tests + C/C++ GoogleTest-compatible module tests
│   ├── integration/      # End-to-end simulator-to-C pipeline tests
│   └── sil/              # Fault scenarios, boundary-value, negative, state & regression SIL tests
├── dashboard/            # Streamlit monitoring & interactive SIL runner UI
├── config/               # thresholds.json & scenarios.json
├── reports/              # Generated HTML & JSON test reports
├── logs/                 # Raw SIL TX/RX NDJSON logs & pytest run logs
├── docs/                 # architecture.md & interview_qa.md
├── .github/workflows/    # GitHub Actions CI pipeline
├── CMakeLists.txt
├── Makefile
├── pytest.ini
└── requirements.txt
```

---

## Quick Start

### 1. Set Up Python Environment
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Compile Embedded C Binary & Run C/C++ Unit Tests
Using `make` (works anywhere with `gcc` and `g++`):
```bash
make test
```
Or using `cmake` (runs GoogleTest automatically when `GTest` is installed):
```bash
cmake -S . -B cmake-build
cmake --build cmake-build
ctest --test-dir cmake-build --output-on-failure
```

### 3. Run Full Automated Pytest SIL Suite & Generate Reports
```bash
pytest --html=reports/test_report.html --self-contained-html -v
```
Generated outputs:
- `reports/test_report.html` — Self-contained HTML test report
- `reports/sil_summary.json` — Structured PASS/FAIL summary & scenario breakdown
- `logs/pytest_run.log` and `logs/sil_<scenario>_<timestamp>.log` — Execution logs

### 4. Launch Streamlit Dashboard
```bash
streamlit run dashboard/app.py
```

---

## Fault Catalog (`config/thresholds.json`)

| Fault ID | Description | Detection Condition | Severity | Recovery Condition |
| :--- | :--- | :--- | :--- | :--- |
| `FLT_001` | Coolant Overheating | `>= 100.0 °C` (Warn) / `>= 108.0 °C` (Crit) | `WARNING` / `CRITICAL` | `<= 92.0 °C` |
| `FLT_002` | Low Oil Pressure | `rpm >= 600`: `<= 200.0 kPa` / `<= 120.0 kPa` | `WARNING` / `CRITICAL` | `>= 240.0 kPa` or `OFF` |
| `FLT_003` | Low Battery Voltage | `<= 22.0 V` (non-crank) / `<= 19.0 V` | `WARNING` / `CRITICAL` | `>= 24.5 V` |
| `FLT_004` | Engine Overspeed | `> 1650.0 RPM` / `>= 1725.0 RPM` | `WARNING` / `CRITICAL` | `<= 1550.0 RPM` |
| `FLT_005` | Sensor Disconnection | Missing channel for `>= 2` ticks | `CRITICAL` | All channels present |
| `FLT_006` | Invalid Sensor Data | Outside physical bounds or `NaN`/`Inf` | `WARNING` | All channels in bounds |
| `FLT_007` | Stuck Sensor | Unchanged while running for `>= 8` ticks | `WARNING` | Normal signal variation |
| `FLT_008` | Abnormal Engine Load | `> 100%` overload or `> 25%` in non-load state | `WARNING` / `CRITICAL` | `<= 95%` & state-consistent |

---

## Additional Documentation

- [System Architecture & SIL vs. HIL](docs/architecture.md)
- [Embedded & SIL Interview Q&A](docs/interview_qa.md)
