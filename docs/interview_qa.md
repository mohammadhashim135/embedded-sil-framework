# Interview Questions & Answers — Diesel Engine SIL Framework

### 1. What is the difference between SIL, MIL, and HIL testing in automotive/power-gen embedded systems?
**Answer:**
- **MIL (Model-in-the-Loop)** tests control algorithms purely as mathematical models (e.g., Simulink or Python prototypes) before C code exists.
- **SIL (Software-in-the-Loop)** compiles the actual production C/C++ embedded logic and executes it against a simulated plant and sensor model on a host PC. In this project, Python simulates the diesel engine and sensors, while the **real compiled `diesel_ecu` C binary** processes every frame over `stdin`/`stdout`.
- **HIL (Hardware-in-the-Loop)** flashes the binary onto physical target ECU hardware and connects it to a real-time simulator generating real electrical voltages, PWM signals, and CAN messages to verify low-level drivers, timing jitter, and electrical fault tolerance.

---

### 2. Why did you separate `sensor_interface`, `state_manager`, `fault_manager`, and `engine_monitor` instead of putting everything in `main.c`?
**Answer:**
In production embedded software (AUTOSAR-style or layered C), separating **I/O adaptation (`main.c` / `sil_protocol.c`)** from **signal conditioning (`sensor_interface.c`)**, **operating mode logic (`state_manager.c`)**, and **diagnostics (`fault_manager.c`)** allows the core monitoring modules to be compiled unchanged for either a host SIL executable or a target microcontroller where `main.c` reads real ADC/CAN registers instead of JSON over `stdin`. It also enables isolated unit testing in C/C++ (`test_c_modules.cpp`).

---

### 3. How does your framework prevent transient sensor noise from causing false fault alarms?
**Answer:**
Two mechanisms work together:
1. **Signal conditioning (`sensor_interface.c`)**: Out-of-range spikes (`NaN`, `Inf`, or outside physical ADC bounds) are rejected before updating the EMA filter, preventing corrupted averages.
2. **Temporal debouncing & hysteresis (`fault_manager.c`)**: Every threshold fault requires `debounce_detect_ticks` consecutive violations before activating, and requires crossing a stricter recovery band (e.g., overheating trips at `>= 100.0 °C` but recovers only when `<= 92.0 °C` for `debounce_recover_ticks`) so readings hovering near a threshold do not chatter on and off.

---

### 4. Why should the embedded C state machine hold its previous state if the RPM sensor disconnects?
**Answer:**
If a speed pickup wire breaks while the generator is running at `1500 RPM` under `NORMAL_LOAD`, raw RPM reads missing or `0`. Naively transitioning to `OFF` would disable running-only diagnostics (like low oil pressure monitoring) and corrupt operating-state logs. Holding the last valid operating state while raising `FLT_005` (`Sensor Disconnection`) ensures safe fault containment and accurate diagnostics—verified by our regression test `test_regression_rpm_disconnect_holds_state_safely`.

---

### 5. Why do you evaluate thresholds against validated raw values while displaying EMA-filtered values?
**Answer:**
An exponential moving average introduces phase lag on step changes. In boundary-value verification, if coolant temperature jumps to exactly `100.0 °C` for 3 ticks, heavy EMA smoothing can delay the filtered value below `100.0 °C` and mask a threshold failure. Evaluating thresholds on the validated, range-checked sample combined with integer tick debouncing ensures deterministic, history-independent boundary precision (`99.9 °C` vs `100.0 °C`) while still providing smoothed telemetry for dashboard visualization.

---

### 6. How did you handle stuck-sensor detection without false positives during steady `IDLE`?
**Answer:**
During `IDLE`, engine load is legitimately `0.0%` continuously. Flagging identical consecutive values on `load_pct` at `0%` in `IDLE` would cause false `FLT_007` alarms. Our `sensor_interface.c` exempts `load_pct == 0.0` during `IDLE` while checking all dynamic telemetry channels (`rpm`, `coolant_temp`, `oil_pressure`, `battery_voltage`) across running states (`IDLE`, `NORMAL_LOAD`, `HIGH_LOAD`).

---

### 7. Why is an out-of-process `subprocess.Popen` bridge stronger for SIL than `ctypes` bindings alone?
**Answer:**
Calling C functions via `ctypes` runs inside Python's process and memory space, which only tests a shared library ABI. Executing the standalone compiled `diesel_ecu` binary over `stdin`/`stdout` tests the **full application lifecycle**: CLI configuration loading (`--config config/thresholds.json`), process startup/shutdown, memory safety, stdio framing, and real executable exit codes—just like a black-box ECU node.

---

### 8. How does your engine plant model avoid unrealistic instantaneous jumps?
**Answer:**
`DieselEngineModel` models slew-rate limits on RPM (`max_rpm_slew_up`, `max_rpm_slew_down`) and load (`max_load_slew`), transient governor speed droop on load steps, first-order thermal RC inertia for coolant heating/cooling (`thermal_tau_heat_s`, `thermal_tau_cool_s`), hydraulic lag on oil pressure coupled to RPM and viscosity, and electrical bus lag including starter cranking voltage sag and alternator recovery.
