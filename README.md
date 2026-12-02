<div align="center">

# 🚘 Diesel Engine SIL Framework

### A virtual powertrain. A real C ECU. No hardware required.

Simulate a diesel generator, inject sensor faults, and verify embedded monitoring logic in a compiled C11 ECU through a Python-driven Software-in-the-Loop (SIL) pipeline.

![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)
![C](https://img.shields.io/badge/Embedded-C11-A8B9CC?logo=c&logoColor=white)
![Dashboard](https://img.shields.io/badge/UI-Streamlit-FF4B4B?logo=streamlit&logoColor=white)
![Tests](https://img.shields.io/badge/Tests-pytest-0A9EDC?logo=pytest&logoColor=white)

</div>

---

## 🚦 What is this?

This project puts embedded engine-monitoring software through realistic software simulations. A Python plant model produces engine signals. A sensor layer can distort or drop them. The data then travels as newline-delimited JSON (NDJSON) to a **compiled C11 ECU executable** and back, where the result is checked and logged.

Explore the system in a Streamlit cockpit dashboard, run test scenarios from the command line, or use the framework as a starting point for embedded SIL experiments.

> **Hardware-free by design:** the ECU executable runs on your computer. This project does not connect to, control, or validate a real engine or vehicle.

## ✨ Highlights

| | Capability | What you can explore |
|---|---|---|
| 🏭 | **Diesel plant model** | RPM, coolant temperature, oil pressure, battery voltage, and load across six operating states. |
| 🧪 | **Sensor fault injection** | Normal signals, noise, drift, missing data, out-of-range values, stuck signals, and intermittent faults. |
| ⚙️ | **C11 ECU logic** | Sensor validation, operating-state transitions, fault detection and recovery, and engine health classification. |
| 🔁 | **Real SIL execution** | Python streams NDJSON to a compiled ECU process over standard input/output pipes. |
| 📊 | **Cockpit dashboard** | Inspect gauges, telemetry, state, sensor status, faults, and test results in Streamlit. |
| 📋 | **Repeatable scenarios** | Run nominal operation and configured engine and sensor fault profiles from JSON. |

## 🧭 How the pieces connect

```mermaid
flowchart LR
    C["JSON config<br/>thresholds + scenarios"] --> P["Python plant<br/>engine + sensors"]
    P -->|"NDJSON input"| R["SIL runner"]
    R <-->|"stdin / stdout"| E["Compiled C11 ECU"]
    E -->|"NDJSON output"| V["Validator + logs"]
    V --> T["pytest suite"]
    V --> D["Streamlit cockpit"]
```

## 🚀 Quick start

### Requirements

- Python 3.12 or newer
- GCC and G++ (or another compatible C/C++ toolchain)
- Make

### Install and run

```bash
git clone <repository-url>
cd embedded-sil-framework

python3 -m venv .venv
source .venv/bin/activate       # Windows: .venv\Scripts\activate
pip install -r requirements.txt

make                            # Build the C ECU
streamlit run dashboard/app.py  # Launch the cockpit
```

Open the local URL printed by Streamlit (usually `http://localhost:8501`). The dashboard uses the project's dark cockpit theme from `.streamlit/config.toml`.

## 🧰 Run checks

Build the ECU and run the C/C++ module checks:

```bash
make test
```

Run the Python and SIL suite:

```bash
pytest --html=reports/test_report.html --self-contained-html -v
```

The test run can write an HTML report, a JSON summary, and execution logs under `reports/` and `logs/`. Those generated files are local outputs and are ignored by Git.

## 🧩 What gets simulated

### Operating states

`OFF` → `STARTING` → `IDLE` → `NORMAL_LOAD` → `HIGH_LOAD` → `SHUTDOWN`

The plant models signal slew, thermal response, oil-pressure lag, governor droop, and battery sag during cranking. Sensor channels can be healthy or faulted independently.

### Fault scenarios

The profiles in [`config/scenarios.json`](config/scenarios.json) cover normal operation, overheating, low oil pressure, low battery voltage, overspeed, abnormal load, sensor disconnection, invalid sensor data, and a stuck sensor. Thresholds and recovery behavior are configurable in [`config/thresholds.json`](config/thresholds.json).

| Fault | Diagnostic behavior |
|---|---|
| `FLT_001` | Coolant over-temperature |
| `FLT_002` | Low oil pressure |
| `FLT_003` | Low battery voltage |
| `FLT_004` | Engine overspeed |
| `FLT_005` | Sensor disconnection |
| `FLT_006` | Invalid sensor data |
| `FLT_007` | Stuck sensor |
| `FLT_008` | Abnormal engine load |

Fault detection includes debounce and severity handling; recovery uses configured thresholds and hysteresis where applicable.

## 🗂️ Project map

```text
embedded-sil-framework/
├── .github/workflows/  # CI build and test workflow
├── .streamlit/         # Shared dashboard theme
├── config/             # Thresholds and scenario profiles
├── dashboard/          # Streamlit app and cockpit components
├── docs/               # Architecture and interview notes
├── embedded/           # C11 ECU headers and implementation
├── sil/                # Compiler, subprocess runner, validator
├── simulator/          # Engine model, sensors, profile loading
├── tests/              # Python, integration, SIL, and C++ tests
├── logs/               # Generated runtime logs (ignored)
└── reports/            # Generated test reports (ignored)
```

## 🧱 Technology

**Python · C11 · Streamlit · pytest · Make · CMake · NDJSON**

## 📚 More information

- [Architecture and SIL/HIL comparison](docs/architecture.md)
- [Embedded and SIL interview Q&A](docs/interview_qa.md)
- [CI workflow](.github/workflows/ci.yml)

---

<div align="center">

**Built by Mohammad Hashim**

</div>
