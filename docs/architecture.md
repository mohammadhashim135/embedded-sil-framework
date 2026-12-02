# Architecture & SIL vs. HIL Guide

## 1. System Architecture Diagram

```mermaid
flowchart LR
    CFG["config/\nthresholds.json & scenarios.json"] --> ENG["Diesel Engine Plant\nsimulator/engine_model.py"]
    CFG --> SNS["Sensor Simulator\nsimulator/sensor_simulator.py"]
    CFG --> ECU["Compiled C Binary\nbuild/diesel_ecu"]

    ENG -->|"True Physical State\nRPM, Temp, Oil, Batt, Load"| SNS
    SNS -->|"NDJSON Sensor Frame\n(stdin pipe)"| RUN["SIL Runner\nsil/runner.py"]
    RUN <-->|"Subprocess Pipe\nReal C Execution"| ECU
    RUN -->|"NDJSON ECU Output\nState, Faults, Health"| VAL["SIL Validator\nsil/validator.py"]

    VAL --> PYTEST["Automated pytest Suite\ntests/"]
    PYTEST --> RPTS["reports/\ntest_report.html & sil_summary.json"]
    RUN --> LOGS["logs/\nsil_*.log"]
    RUN --> DASH["Streamlit Dashboard\ndashboard/app.py"]
    RPTS --> DASH
```

## 2. Embedded C Software Architecture

The C application is intentionally modular with zero business logic inside `main.c`:

- `embedded/include/engine_types.h` — Shared enums, threshold config struct, sensor/fault/monitor data models.
- `embedded/src/sensor_interface.c` — Range validation, disconnection streak tracking, stuck-sensor detection, and EMA filtering.
- `embedded/src/state_manager.c` — 6-state FSM (`OFF`, `STARTING`, `IDLE`, `NORMAL_LOAD`, `HIGH_LOAD`, `SHUTDOWN`) with RPM-dropout hold and load hysteresis (`75%` / `72%`).
- `embedded/src/fault_manager.c` — Configurable evaluation of `FLT_001` through `FLT_008` with detection debounce, severity escalation, recovery hysteresis, and explicit clearing.
- `embedded/src/engine_monitor.c` — Orchestrates one deterministic control tick and derives overall engine health (`HEALTHY`, `DEGRADED`, `WARNING`, `CRITICAL`).
- `embedded/src/sil_protocol.c` — Zero-dependency C11 NDJSON frame parser, threshold config loader, and telemetry serializer.
- `embedded/src/main.c` — Thin CLI/SIL I/O loop reading `stdin` and flushing `stdout`.

## 3. Software-in-the-Loop (SIL) vs. Hardware-in-the-Loop (HIL)

| Aspect | Software-in-the-Loop (SIL) | Hardware-in-the-Loop (HIL) |
| :--- | :--- | :--- |
| **Execution Target** | Compiled C application executed natively on host OS | Production firmware flashed onto target ECU MCU |
| **Interfaces** | Virtual plant/sensor streams over IPC (`stdin`/`stdout` NDJSON) | Physical DACs, PWM, CAN/J1939 buses, fault insertion units |
| **Time Domain** | Discrete logical simulation ticks (`dt_ms`); runs faster than real time | Hard real-time deterministic execution synchronized to physical hardware |
| **Primary Verification Focus** | State machines, fault thresholds, debounce, sensor fault handling, regressions | Electrical I/O, ADC/CAN drivers, RTOS interrupt latency, hardware watchdogs |
| **CI/CD Integration** | Runs locally or in GitHub Actions on every commit with zero bench hardware | Requires dedicated lab benches and scheduled test windows |
