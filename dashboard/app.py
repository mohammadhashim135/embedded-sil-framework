"""Streamlit Dashboard for Diesel Engine Monitoring & Embedded SIL Verification."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from sil.compiler import ensure_compiled  # noqa: E402
from sil.runner import SILRunner  # noqa: E402
from sil.validator import SILValidator  # noqa: E402
from simulator.profiles import load_scenarios  # noqa: E402
from simulator.sensor_simulator import (  # noqa: E402
    SENSOR_CHANNELS,
    SensorFaultMode,
    SensorFaultRule,
    SensorSimulator,
)


SCENARIOS_PATH = PROJECT_ROOT / "config" / "scenarios.json"
SUMMARY_PATH = PROJECT_ROOT / "reports" / "sil_summary.json"
HTML_REPORT_PATH = PROJECT_ROOT / "reports" / "test_report.html"


st.set_page_config(
    page_title="Diesel Engine SIL Monitoring Framework",
    page_icon="⚙️",
    layout="wide",
)

st.title("⚙️ Diesel Engine Monitoring & Embedded Software SIL Dashboard")
st.caption(
    "Executes the real compiled embedded C binary (`build/diesel_ecu`) against simulated diesel generator sensor streams."
)

scenarios = load_scenarios(SCENARIOS_PATH)

with st.sidebar:
    st.header("SIL Simulation Controls")
    selected_name = st.selectbox(
        "Engine Operating Scenario",
        options=list(scenarios.keys()),
        index=0,
    )
    profile = scenarios[selected_name]
    st.info(profile.description)

    enable_noise = st.checkbox("Enable Baseline Sensor Noise", value=True)
    seed = st.number_input("RNG Seed", min_value=0, max_value=99999, value=42, step=1)

    st.divider()
    st.subheader("Optional Extra Sensor Fault")
    extra_fault_enabled = st.checkbox("Inject Ad-hoc Sensor Fault", value=False)
    extra_channel = st.selectbox("Channel", options=list(SENSOR_CHANNELS))
    extra_mode = st.selectbox(
        "Fault Mode",
        options=[
            SensorFaultMode.MISSING.value,
            SensorFaultMode.OUT_OF_RANGE.value,
            SensorFaultMode.STUCK.value,
            SensorFaultMode.DRIFT.value,
            SensorFaultMode.INTERMITTENT.value,
        ],
    )
    extra_start = st.number_input("Start Tick", min_value=1, max_value=200, value=12)
    extra_end = st.number_input("End Tick", min_value=1, max_value=300, value=25)

    run_sil_btn = st.button("▶ Run SIL Test", type="primary", width="stretch")
    run_pytest_btn = st.button("🧪 Run Full Pytest Suite", width="stretch")


if run_pytest_btn:
    with st.spinner("Compiling C binary and running full pytest suite..."):
        ensure_compiled(PROJECT_ROOT)
        proc = subprocess.run(
            [
                sys.executable,
                "-m",
                "pytest",
                f"--html={HTML_REPORT_PATH}",
                "--self-contained-html",
            ],
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode == 0:
            st.success("Full pytest suite passed! Reports updated in reports/.")
        else:
            st.error("Some pytest cases failed. Check Test Report Summary below.")


if run_sil_btn or "last_sil_run" not in st.session_state:
    binary_path = ensure_compiled(PROJECT_ROOT)
    runner = SILRunner(binary_path=binary_path)

    snapshots = profile.run()
    rules = [SensorFaultRule.from_dict(r) for r in profile.sensor_faults]
    if extra_fault_enabled:
        params = {"value": 9999.0} if extra_mode == "OUT_OF_RANGE" else {}
        if extra_mode == "DRIFT":
            params = {"rate_per_tick": 1.5}
        rules.append(
            SensorFaultRule(
                channel=extra_channel,
                mode=SensorFaultMode(extra_mode),
                start_tick=int(extra_start),
                end_tick=int(extra_end),
                params=params,
            )
        )

    sim = SensorSimulator(rules=rules, seed=int(seed), enable_baseline_noise=enable_noise)
    frames = sim.simulate_stream(snapshots, dt_s=profile.dt_s)
    sil_result = runner.run_frames(
        frames=frames,
        scenario_name=selected_name,
        plant_snapshots=snapshots,
        write_log=True,
    )
    validation = SILValidator.validate(sil_result, profile.expected)
    st.session_state["last_sil_run"] = (sil_result, validation, extra_fault_enabled)


sil_result, validation, has_extra_fault = st.session_state["last_sil_run"]
outputs = sil_result.ecu_outputs
latest = outputs[-1]

# 1. Top SIL Execution & Engine Status Banner
st.subheader("1. Diesel Engine & SIL Execution Status")
c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Operating State (C ECU)", latest.state)
c2.metric("Engine Health (Final)", latest.health)
c3.metric("Faults Seen / Active", f"{len(sil_result.all_faults_seen())} / {latest.fault_count}")
c4.metric("SIL Exec Time", f"{sil_result.duration_ms:.2f} ms")
if has_extra_fault:
    c5.metric("Scenario Assertion", "CUSTOM INJECTION")
else:
    c5.metric("Scenario Assertion", "PASS" if validation.passed else "FAIL")

st.caption(
    f"Binary: `{sil_result.binary_path}` | Exit Code: `{sil_result.exit_code}` | "
    f"Ticks Executed: `{len(outputs)}` | Log: `{sil_result.log_path}`"
)
if not has_extra_fault and not validation.passed:
    st.error("Validation errors: " + "; ".join(validation.errors))

# 2. Live/Final Gauge Metrics (RPM, Coolant Temp, Oil Pressure, Battery Voltage, Engine Load)
st.subheader("2. Engine Telemetry Parameters (Filtered by Embedded C)")
tick_idx = st.slider(
    "Inspect Simulation Tick",
    min_value=1,
    max_value=len(outputs),
    value=len(outputs),
)
inspected = outputs[tick_idx - 1]
m1, m2, m3, m4, m5 = st.columns(5)
m1.metric("RPM", f"{inspected.filtered['rpm']:.1f}")
m2.metric("Coolant Temp (°C)", f"{inspected.filtered['coolant_temp']:.1f}")
m3.metric("Oil Pressure (kPa)", f"{inspected.filtered['oil_pressure']:.1f}")
m4.metric("Battery Voltage (V)", f"{inspected.filtered['battery_voltage']:.2f}")
m5.metric("Engine Load (%)", f"{inspected.filtered['load_pct']:.1f}")

# Time-series Charts
df = pd.DataFrame(
    [
        {
            "tick": o.tick,
            "time_s": o.tick * scenarios.get(sil_result.scenario_name, profile).dt_s,
            "rpm": o.filtered["rpm"],
            "coolant_temp_c": o.filtered["coolant_temp"],
            "oil_pressure_kpa": o.filtered["oil_pressure"],
            "battery_voltage_v": o.filtered["battery_voltage"],
            "load_pct": o.filtered["load_pct"],
            "fault_count": o.fault_count,
            "state": o.state,
        }
        for o in outputs
    ]
).set_index("tick")

ch_col1, ch_col2 = st.columns(2)
with ch_col1:
    st.markdown("**Engine Speed (RPM) & Load (%)**")
    st.line_chart(df[["rpm", "load_pct"]])
    st.markdown("**Oil Pressure (kPa)**")
    st.line_chart(df[["oil_pressure_kpa"]])
with ch_col2:
    st.markdown("**Coolant Temperature (°C)**")
    st.line_chart(df[["coolant_temp_c"]])
    st.markdown("**Battery Voltage (V) & Active Fault Count**")
    st.line_chart(df[["battery_voltage_v", "fault_count"]])

# 3. Sensor Health & Active Faults at Inspected Tick
st.subheader(f"3. Sensor Health & Active Faults (Tick {inspected.tick} — {inspected.state})")
sh_cols = st.columns(5)
for idx, ch in enumerate(SENSOR_CHANNELS):
    status = inspected.sensor_health[ch]
    sh_cols[idx].metric(ch, status)

fault_rows = []
for o in outputs:
    for f in o.active_faults:
        fault_rows.append(
            {
                "Tick": o.tick,
                "Engine State": o.state,
                "Fault ID": f["id"],
                "Description": f["description"],
                "Severity": f["severity"],
                "Detection Condition": f["detection_condition"],
                "Recovery Condition": f["recovery_condition"],
            }
        )

if inspected.active_faults:
    st.warning(f"{len(inspected.active_faults)} active fault(s) at Tick {inspected.tick}")
    st.dataframe(pd.DataFrame(inspected.active_faults), width="stretch")
else:
    st.success(f"No active faults at Tick {inspected.tick} (Health: {inspected.health})")

if fault_rows:
    with st.expander("Full Fault Timeline Across Run"):
        st.dataframe(pd.DataFrame(fault_rows), width="stretch")

# 4. Pytest Test Report Summary
st.subheader("4. Automated Pytest Test Report Summary")
if SUMMARY_PATH.exists():
    summary_data = json.loads(SUMMARY_PATH.read_text(encoding="utf-8"))
    s_meta = summary_data["summary"]
    r1, r2, r3, r4 = st.columns(4)
    r1.metric("Total Tests", s_meta["total"])
    r2.metric("Passed", s_meta["passed"])
    r3.metric("Failed", s_meta["failed"])
    r4.metric("Pass Rate", f"{s_meta['pass_rate_pct']}%")

    if summary_data.get("scenario_results"):
        st.markdown("**Scenario-Wise SIL Results**")
        st.dataframe(pd.DataFrame(summary_data["scenario_results"]), width="stretch")

    if HTML_REPORT_PATH.exists():
        st.caption(f"HTML Report available at `{HTML_REPORT_PATH}`")
else:
    st.info("No pytest report generated yet. Click 'Run Full Pytest Suite' in the sidebar.")
