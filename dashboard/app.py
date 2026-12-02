"""Premium Streamlit Cockpit for Diesel Engine Monitoring & Embedded SIL Verification."""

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

from dashboard.ui_components import (  # noqa: E402
    LUXURY_CSS,
    build_altair_chart,
    render_cockpit_header,
    render_run_summary_strip,
    render_sensor_health_strip,
    render_state_rail,
    render_svg_gauge,
)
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
THRESHOLDS_PATH = PROJECT_ROOT / "config" / "thresholds.json"
SUMMARY_PATH = PROJECT_ROOT / "reports" / "sil_summary.json"
HTML_REPORT_PATH = PROJECT_ROOT / "reports" / "test_report.html"


st.set_page_config(
    page_title="Powertrain SIL Verification Cockpit",
    page_icon="⚙️",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(LUXURY_CSS, unsafe_allow_html=True)

scenarios = load_scenarios(SCENARIOS_PATH)
thresholds = json.loads(THRESHOLDS_PATH.read_text(encoding="utf-8"))["thresholds"]

with st.sidebar:
    st.markdown(
        '<div style="font-size:0.74rem;letter-spacing:0.14em;text-transform:uppercase;'
        'color:#C9A96E;font-weight:600;margin-bottom:8px;">SIL Control Console</div>',
        unsafe_allow_html=True,
    )
    selected_name = st.selectbox(
        "Engine Operating Scenario",
        options=list(scenarios.keys()),
        index=0,
    )
    profile = scenarios[selected_name]
    st.caption(profile.description)

    enable_noise = st.checkbox("Baseline Sensor Noise", value=True)
    seed = st.number_input("Deterministic Seed", min_value=0, max_value=99999, value=42, step=1)

    run_sil_btn = st.button("▶ Run SIL Simulation", type="primary", width="stretch")
    run_pytest_btn = st.button("🧪 Execute Full Pytest Suite", width="stretch")

    with st.expander("Fault Injection Override", expanded=False):
        extra_fault_enabled = st.checkbox("Inject Ad-hoc Sensor Fault", value=False)
        extra_channel = st.selectbox("Target Sensor Channel", options=list(SENSOR_CHANNELS))
        extra_mode = st.selectbox(
            "Sensor Fault Mode",
            options=[
                SensorFaultMode.MISSING.value,
                SensorFaultMode.OUT_OF_RANGE.value,
                SensorFaultMode.STUCK.value,
                SensorFaultMode.DRIFT.value,
                SensorFaultMode.INTERMITTENT.value,
            ],
        )
        col_t1, col_t2 = st.columns(2)
        extra_start = col_t1.number_input("Start Tick", min_value=1, max_value=200, value=12)
        extra_end = col_t2.number_input("End Tick", min_value=1, max_value=300, value=25)

    st.markdown(
        '<div class="rr-sidebar-plaque">'
        '<div class="rr-sidebar-plaque-top">Designed & Engineered By</div>'
        '<div class="rr-sidebar-plaque-name">Mohammad Hashim</div>'
        '</div>',
        unsafe_allow_html=True,
    )


if run_pytest_btn:
    with st.spinner("Compiling C binary and executing full pytest verification suite..."):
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
            st.toast("All pytest suites passed. Reports refreshed.", icon="✅")
        else:
            st.error("Pytest reported failures. Inspect the Verification Suite tab.")


if run_sil_btn or "last_sil_run" not in st.session_state:
    binary_path = ensure_compiled(PROJECT_ROOT)
    runner = SILRunner(binary_path=binary_path)

    snapshots = profile.run()
    rules = [SensorFaultRule.from_dict(r) for r in profile.sensor_faults]
    if extra_fault_enabled:
        params = {"value": 9999.0} if extra_mode == "OUT_OF_RANGE" else {}
        if extra_mode == "DRIFT":
            params = {"rate_per_tick": 2.5}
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

# Top Header Banner
st.markdown(
    render_cockpit_header(
        scenario_name=sil_result.scenario_name,
        health=latest.health,
        exec_ms=sil_result.duration_ms,
        validation_passed=(None if has_extra_fault else validation.passed),
    ),
    unsafe_allow_html=True,
)

if not has_extra_fault and not validation.passed:
    st.error("SIL Validation Mismatch: " + "; ".join(validation.errors))

peak_rpm = max((o.filtered["rpm"] for o in outputs), default=0.0)
peak_temp = max((o.filtered["coolant_temp"] for o in outputs), default=0.0)
running_oils = [o.filtered["oil_pressure"] for o in outputs if o.filtered["rpm"] >= thresholds["oil_pressure_min_rpm"]]
min_oil_running = min(running_oils) if running_oils else 9999.0
st.markdown(
    render_run_summary_strip(
        peak_rpm=peak_rpm,
        peak_temp=peak_temp,
        min_oil_running=min_oil_running,
        faults_seen_count=len(sil_result.all_faults_seen()),
    ),
    unsafe_allow_html=True,
)

# Tick scrubber directly below summary strip
tick_idx = st.slider(
    "Telemetry Playback Cursor (Tick)",
    min_value=1,
    max_value=len(outputs),
    value=len(outputs),
)
inspected = outputs[tick_idx - 1]
inspected_input = sil_result.sensor_frames[tick_idx - 1]

# Operating State Progress Rail
st.markdown(render_state_rail(inspected.state), unsafe_allow_html=True)

# Tabs for clean executive organization
tab_cockpit, tab_faults, tab_reports = st.tabs(
    ["Cockpit & Telemetry", "Faults & Protocol", "Pytest Reports"]
)

with tab_cockpit:
    oil_standby = (
        "STANDBY"
        if inspected.filtered["rpm"] < thresholds["oil_pressure_min_rpm"]
        else None
    )
    batt_standby = (
        "CRANKING"
        if (
            inspected.state == "STARTING"
            and inspected.filtered["battery_voltage"] > thresholds["battery_voltage_crit_v"]
        )
        else None
    )

    # 5 Bespoke Luxury Radial SVG Gauges
    g_cols = st.columns(5)
    gauges = [
        (
            "Engine Speed",
            inspected.filtered["rpm"],
            "RPM",
            0.0,
            2000.0,
            thresholds["overspeed_warn_rpm"],
            thresholds["overspeed_crit_rpm"],
            False,
            inspected.sensor_health["rpm"],
            0,
            None,
        ),
        (
            "Coolant Temp",
            inspected.filtered["coolant_temp"],
            "°C",
            0.0,
            135.0,
            thresholds["coolant_temp_warn_c"],
            thresholds["coolant_temp_crit_c"],
            False,
            inspected.sensor_health["coolant_temp"],
            1,
            None,
        ),
        (
            "Oil Pressure",
            inspected.filtered["oil_pressure"],
            "kPa",
            0.0,
            600.0,
            thresholds["oil_pressure_warn_kpa"],
            thresholds["oil_pressure_crit_kpa"],
            True,
            inspected.sensor_health["oil_pressure"],
            0,
            oil_standby,
        ),
        (
            "Battery Bus",
            inspected.filtered["battery_voltage"],
            "V",
            14.0,
            32.0,
            thresholds["battery_voltage_warn_v"],
            thresholds["battery_voltage_crit_v"],
            True,
            inspected.sensor_health["battery_voltage"],
            2,
            batt_standby,
        ),
        (
            "Engine Load",
            inspected.filtered["load_pct"],
            "%",
            0.0,
            125.0,
            thresholds["abnormal_load_overload_pct"],
            thresholds["abnormal_load_overload_pct"] + 10.0,
            False,
            inspected.sensor_health["load_pct"],
            1,
            None,
        ),
    ]
    for idx, g in enumerate(gauges):
        with g_cols[idx]:
            st.markdown(render_svg_gauge(*g), unsafe_allow_html=True)

    st.markdown(
        '<div class="rr-section-label" style="margin-top:16px;">Sensor Channel Diagnostics</div>',
        unsafe_allow_html=True,
    )
    st.markdown(render_sensor_health_strip(inspected.sensor_health), unsafe_allow_html=True)

    # Telemetry Trends using Altair
    active_dt = scenarios.get(sil_result.scenario_name, profile).dt_s
    df = pd.DataFrame(
        [
            {
                "tick": o.tick,
                "time_s": round(o.tick * active_dt, 2),
                "rpm": o.filtered["rpm"],
                "coolant_temp": o.filtered["coolant_temp"],
                "oil_pressure": o.filtered["oil_pressure"],
                "battery_voltage": o.filtered["battery_voltage"],
                "load_pct": o.filtered["load_pct"],
                "fault_count": o.fault_count,
                "state": o.state,
            }
            for o in outputs
        ]
    )

    c_left, c_right = st.columns(2)
    with c_left:
        st.markdown('<div class="rr-section-label">Engine Speed (RPM)</div>', unsafe_allow_html=True)
        st.altair_chart(
            build_altair_chart(
                df,
                "rpm",
                "RPM",
                "#C9A96E",
                y_domain=(0, 2000),
                warn_line=thresholds["overspeed_warn_rpm"],
                crit_line=thresholds["overspeed_crit_rpm"],
                inspected_tick=inspected.tick,
            ),
            width="stretch",
        )
        st.markdown('<div class="rr-section-label">Oil Pressure (kPa)</div>', unsafe_allow_html=True)
        st.altair_chart(
            build_altair_chart(
                df,
                "oil_pressure",
                "kPa",
                "#34D399",
                y_domain=(0, 600),
                warn_line=thresholds["oil_pressure_warn_kpa"],
                crit_line=thresholds["oil_pressure_crit_kpa"],
                inspected_tick=inspected.tick,
            ),
            width="stretch",
        )
        st.markdown('<div class="rr-section-label">Generator Load (%)</div>', unsafe_allow_html=True)
        st.altair_chart(
            build_altair_chart(
                df,
                "load_pct",
                "Load %",
                "#A78BFA",
                y_domain=(0, 130),
                warn_line=thresholds["abnormal_load_overload_pct"],
                inspected_tick=inspected.tick,
            ),
            width="stretch",
        )

    with c_right:
        st.markdown('<div class="rr-section-label">Coolant Temperature (°C)</div>', unsafe_allow_html=True)
        st.altair_chart(
            build_altair_chart(
                df,
                "coolant_temp",
                "°C",
                "#F97316",
                y_domain=(15, 135),
                warn_line=thresholds["coolant_temp_warn_c"],
                crit_line=thresholds["coolant_temp_crit_c"],
                inspected_tick=inspected.tick,
            ),
            width="stretch",
        )
        st.markdown('<div class="rr-section-label">Battery Bus Voltage (V)</div>', unsafe_allow_html=True)
        st.altair_chart(
            build_altair_chart(
                df,
                "battery_voltage",
                "Volts",
                "#60A5FA",
                y_domain=(15, 31),
                warn_line=thresholds["battery_voltage_warn_v"],
                crit_line=thresholds["battery_voltage_crit_v"],
                inspected_tick=inspected.tick,
            ),
            width="stretch",
        )
        st.markdown('<div class="rr-section-label">Active Fault Count</div>', unsafe_allow_html=True)
        st.altair_chart(
            build_altair_chart(
                df,
                "fault_count",
                "Faults",
                "#EF4444",
                y_domain=(0, 5),
                inspected_tick=inspected.tick,
            ),
            width="stretch",
        )

with tab_faults:
    st.markdown(
        f'<div class="rr-kpi-grid">'
        f'<div class="rr-kpi-box"><div class="rr-kpi-label">Inspected Tick</div><div class="rr-kpi-val">{inspected.tick} / {len(outputs)}</div></div>'
        f'<div class="rr-kpi-box"><div class="rr-kpi-label">ECU Health</div><div class="rr-kpi-val">{inspected.health}</div></div>'
        f'<div class="rr-kpi-box"><div class="rr-kpi-label">Warning / Shutdown</div><div class="rr-kpi-val">{"YES" if inspected.warning else "NO"} / {"YES" if inspected.shutdown_requested else "NO"}</div></div>'
        f'<div class="rr-kpi-box"><div class="rr-kpi-label">Faults Triggered (Run)</div><div class="rr-kpi-val">{len(sil_result.all_faults_seen())}</div></div>'
        f'</div>',
        unsafe_allow_html=True,
    )

    if inspected.active_faults:
        st.warning(f"{len(inspected.active_faults)} active fault(s) reported by C ECU at Tick {inspected.tick}")
        st.dataframe(pd.DataFrame(inspected.active_faults), width="stretch")
    else:
        st.success(f"No active faults at Tick {inspected.tick} ({inspected.state})")

    fault_rows = []
    for o in outputs:
        for f in o.active_faults:
            fault_rows.append(
                {
                    "Tick": o.tick,
                    "State": o.state,
                    "Fault ID": f["id"],
                    "Description": f["description"],
                    "Severity": f["severity"],
                    "Detection Condition": f["detection_condition"],
                    "Recovery Condition": f["recovery_condition"],
                }
            )
    if fault_rows:
        st.markdown('<div class="rr-section-label" style="margin-top:14px;">Full Run Fault Timeline</div>', unsafe_allow_html=True)
        st.dataframe(pd.DataFrame(fault_rows), width="stretch")

    st.markdown('<div class="rr-section-label" style="margin-top:16px;">Live SIL Binary I/O Frame (stdin ↔ stdout)</div>', unsafe_allow_html=True)
    io_c1, io_c2 = st.columns(2)
    with io_c1:
        st.caption("Python Simulator → `diesel_ecu` (`stdin` JSON)")
        st.json(inspected_input.to_wire_dict())
    with io_c2:
        st.caption("`diesel_ecu` (`stdout` JSON) → SIL Validator")
        st.json(inspected.raw_json)

    rel_bin = sil_result.binary_path.relative_to(PROJECT_ROOT) if sil_result.binary_path.is_relative_to(PROJECT_ROOT) else sil_result.binary_path.name
    rel_log = (
        sil_result.log_path.relative_to(PROJECT_ROOT)
        if sil_result.log_path and sil_result.log_path.is_relative_to(PROJECT_ROOT)
        else sil_result.log_path
    )
    st.markdown(
        f'<div class="rr-pill-row" style="margin-top:10px;">'
        f'<span class="rr-pill">BINARY: {rel_bin}</span>'
        f'<span class="rr-pill">EXIT CODE: {sil_result.exit_code}</span>'
        f'<span class="rr-pill">LOG: {rel_log}</span>'
        f'</div>',
        unsafe_allow_html=True,
    )

with tab_reports:
    if SUMMARY_PATH.exists():
        summary_data = json.loads(SUMMARY_PATH.read_text(encoding="utf-8"))
        s_meta = summary_data["summary"]
        failed_color = "#FCA5A5" if s_meta["failed"] > 0 else "#6EE7B7"
        st.markdown(
            f'<div class="rr-kpi-grid">'
            f'<div class="rr-kpi-box"><div class="rr-kpi-label">Total Automated Tests</div><div class="rr-kpi-val">{s_meta["total"]}</div></div>'
            f'<div class="rr-kpi-box"><div class="rr-kpi-label">Passed</div><div class="rr-kpi-val" style="color:#6EE7B7;">{s_meta["passed"]}</div></div>'
            f'<div class="rr-kpi-box"><div class="rr-kpi-label">Failed</div><div class="rr-kpi-val" style="color:{failed_color};">{s_meta["failed"]}</div></div>'
            f'<div class="rr-kpi-box"><div class="rr-kpi-label">Pass Rate</div><div class="rr-kpi-val" style="color:#E5C88E;">{s_meta["pass_rate_pct"]}%</div></div>'
            f'</div>',
            unsafe_allow_html=True,
        )
        if summary_data.get("scenario_results"):
            st.markdown('<div class="rr-section-label">Scenario-Wise SIL Verification Matrix</div>', unsafe_allow_html=True)
            clean_scenarios = []
            for row in summary_data["scenario_results"]:
                raw_name = row.get("name", "")
                sc_label = raw_name.split("[")[-1].rstrip("]") if "[" in raw_name else raw_name
                clean_scenarios.append(
                    {
                        "Scenario": sc_label,
                        "Outcome": str(row.get("outcome", "")).upper(),
                        "Duration (s)": row.get("duration_s", 0.0),
                    }
                )
            st.dataframe(pd.DataFrame(clean_scenarios), width="stretch", hide_index=True)

        if summary_data.get("failed_tests"):
            st.markdown('<div class="rr-section-label">Failed Test Details</div>', unsafe_allow_html=True)
            st.dataframe(pd.DataFrame(summary_data["failed_tests"]), width="stretch")

        if HTML_REPORT_PATH.exists():
            rel_html = HTML_REPORT_PATH.relative_to(PROJECT_ROOT)
            st.markdown(
                f'<div class="rr-pill-row" style="margin-top:10px;">'
                f'<span class="rr-pill">GENERATED: {summary_data["generated_at_utc"]}</span>'
                f'<span class="rr-pill rr-pill-gold">HTML REPORT: {rel_html}</span>'
                f'</div>',
                unsafe_allow_html=True,
            )
    else:
        st.info("No pytest report summary found. Click 'Execute Full Pytest Suite' in the sidebar.")
