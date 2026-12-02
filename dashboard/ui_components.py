"""Bespoke luxury automotive / powertrain cockpit UI components for Streamlit."""

from __future__ import annotations

import math
from typing import Optional, Tuple

import altair as alt
import pandas as pd


LUXURY_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600;700&display=swap');

html, body, [class*="css"] {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
}

.stApp {
    background:
        radial-gradient(ellipse 80% 50% at 50% -10%, rgba(201, 169, 110, 0.12) 0%, transparent 60%),
        radial-gradient(circle at 15% 20%, #141B29 0%, #090C12 48%, #05070B 100%);
    color: #EDF1F7;
}

section[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #0D111A 0%, #07090E 100%);
    border-right: 1px solid rgba(201, 169, 110, 0.25);
}

section[data-testid="stSidebar"] .block-container {
    padding-top: 1rem;
    padding-bottom: 1rem;
}

/* Primary & Secondary button styling */
.stButton > button[kind="primary"] {
    background: linear-gradient(135deg, #EDD39C 0%, #C59B52 100%) !important;
    color: #080A0F !important;
    border: 1px solid #F6E2B8 !important;
    font-weight: 700 !important;
    letter-spacing: 0.05em;
    text-transform: uppercase;
    font-size: 0.78rem !important;
    box-shadow: 0 8px 22px rgba(201, 169, 110, 0.28);
}

.stButton > button[kind="primary"]:hover {
    background: linear-gradient(135deg, #F5DFB0 0%, #D4AC63 100%) !important;
    color: #05070A !important;
    box-shadow: 0 10px 26px rgba(201, 169, 110, 0.40);
}

.stButton > button[kind="secondary"] {
    background: rgba(255, 255, 255, 0.04) !important;
    color: #E8EDF5 !important;
    border: 1px solid rgba(201, 169, 110, 0.44) !important;
    font-weight: 600 !important;
    letter-spacing: 0.04em;
    font-size: 0.78rem !important;
}

.stButton > button[kind="secondary"]:hover {
    background: rgba(201, 169, 110, 0.14) !important;
    border-color: rgba(201, 169, 110, 0.80) !important;
}

.block-container {
    padding-top: 1.1rem;
    padding-bottom: 2rem;
    max-width: 1460px;
}

#MainMenu {visibility: hidden;}
footer {visibility: hidden;}
[data-testid="stToolbar"] {visibility: hidden;}
header[data-testid="stHeader"] {background: transparent; height: 2rem;}

/* Bespoke Luxury Cockpit Header */
.rr-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 16px;
    padding: 18px 24px;
    margin-bottom: 14px;
    border-radius: 16px;
    background:
        linear-gradient(135deg, rgba(24, 31, 46, 0.94) 0%, rgba(11, 14, 21, 0.98) 100%);
    border: 1px solid rgba(201, 169, 110, 0.42);
    box-shadow:
        0 18px 42px rgba(0, 0, 0, 0.55),
        inset 0 1px 0 rgba(255, 255, 255, 0.08),
        0 0 28px rgba(201, 169, 110, 0.08);
}

.rr-brand {
    display: flex;
    align-items: center;
    gap: 16px;
    min-width: 260px;
}

.rr-title {
    font-size: 1.22rem;
    font-weight: 700;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    color: #F8FAFC;
    margin: 0;
}

.rr-subtitle {
    font-size: 0.74rem;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: #B4C0D2;
    margin-top: 4px;
}

.rr-author-plaque {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    padding: 6px 13px;
    border-radius: 999px;
    background: linear-gradient(135deg, rgba(201, 169, 110, 0.20) 0%, rgba(201, 169, 110, 0.06) 100%);
    border: 1px solid rgba(229, 200, 142, 0.60);
    font-size: 0.72rem;
    font-weight: 600;
    letter-spacing: 0.09em;
    text-transform: uppercase;
    color: #F7E5BC;
    white-space: nowrap;
}

.rr-pill-row {
    display: flex;
    align-items: center;
    gap: 8px;
    flex-wrap: wrap;
}

.rr-pill {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.71rem;
    font-weight: 600;
    letter-spacing: 0.07em;
    text-transform: uppercase;
    padding: 5px 11px;
    border-radius: 999px;
    border: 1px solid rgba(255, 255, 255, 0.18);
    background: rgba(255, 255, 255, 0.06);
    color: #E2E8F0;
    white-space: nowrap;
}

.rr-pill-gold {
    border-color: rgba(201, 169, 110, 0.55);
    background: rgba(201, 169, 110, 0.15);
    color: #F0D6A0;
}

.rr-pill-healthy {
    border-color: rgba(52, 211, 153, 0.55);
    background: rgba(52, 211, 153, 0.14);
    color: #6EE7B7;
}

.rr-pill-warning {
    border-color: rgba(245, 158, 11, 0.60);
    background: rgba(245, 158, 11, 0.16);
    color: #FCD34D;
}

.rr-pill-critical {
    border-color: rgba(239, 68, 68, 0.65);
    background: rgba(239, 68, 68, 0.20);
    color: #FCA5A5;
}

.rr-pill-degraded {
    border-color: rgba(96, 165, 250, 0.55);
    background: rgba(96, 165, 250, 0.16);
    color: #93C5FD;
}

.rr-panel {
    background: linear-gradient(180deg, rgba(19, 24, 35, 0.92) 0%, rgba(11, 14, 21, 0.96) 100%);
    border: 1px solid rgba(148, 163, 184, 0.18);
    border-radius: 14px;
    padding: 14px 16px;
    box-shadow: 0 10px 28px rgba(0, 0, 0, 0.38);
    margin-bottom: 14px;
}

.rr-section-label {
    font-size: 0.71rem;
    font-weight: 700;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: #E2C388;
    margin-bottom: 8px;
}

.rr-state-rail {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(110px, 1fr));
    gap: 8px;
}

.rr-state-node {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 6px;
    padding: 9px 6px;
    border-radius: 10px;
    border: 1px solid rgba(148, 163, 184, 0.24);
    background: rgba(255, 255, 255, 0.03);
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.73rem;
    font-weight: 500;
    letter-spacing: 0.05em;
    color: #A8B4C8;
}

.rr-state-node-active {
    border-color: rgba(235, 206, 145, 0.90);
    background: linear-gradient(180deg, rgba(201, 169, 110, 0.28) 0%, rgba(201, 169, 110, 0.10) 100%);
    color: #FFF6E0;
    font-weight: 700;
    box-shadow: 0 0 22px rgba(201, 169, 110, 0.28);
}

.rr-gauge-card {
    background:
        radial-gradient(circle at 50% 25%, rgba(30, 39, 58, 0.70) 0%, rgba(11, 14, 21, 0.98) 75%);
    border: 1px solid rgba(201, 169, 110, 0.24);
    border-radius: 16px;
    padding: 12px 8px 11px 8px;
    text-align: center;
    box-shadow:
        0 12px 28px rgba(0, 0, 0, 0.45),
        inset 0 1px 0 rgba(255, 255, 255, 0.06);
}

.rr-gauge-title {
    font-size: 0.70rem;
    font-weight: 700;
    letter-spacing: 0.11em;
    text-transform: uppercase;
    color: #DCE4F0;
    margin-bottom: 2px;
    white-space: nowrap;
}

.rr-gauge-footer {
    margin-top: 2px;
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.70rem;
    font-weight: 700;
    letter-spacing: 0.07em;
}

.rr-sensor-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(175px, 1fr));
    gap: 10px;
    margin-bottom: 14px;
}

.rr-sensor-card {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    padding: 10px 12px;
    border-radius: 10px;
    background: rgba(18, 23, 33, 0.92);
    border: 1px solid rgba(148, 163, 184, 0.20);
}

.rr-sensor-name {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.73rem;
    font-weight: 600;
    color: #DCE4F0;
    text-transform: uppercase;
    white-space: nowrap;
}

.rr-sensor-status {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.72rem;
    font-weight: 700;
    white-space: nowrap;
}

.rr-kpi-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
    gap: 10px;
    margin-bottom: 14px;
}

.rr-kpi-box {
    background: linear-gradient(180deg, rgba(20, 25, 36, 0.94) 0%, rgba(12, 15, 22, 0.98) 100%);
    border: 1px solid rgba(201, 169, 110, 0.26);
    border-radius: 12px;
    padding: 12px 15px;
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.04);
}

.rr-kpi-label {
    font-size: 0.67rem;
    letter-spacing: 0.11em;
    text-transform: uppercase;
    color: #A8B5C9;
}

.rr-kpi-val {
    font-family: 'JetBrains Mono', monospace;
    font-size: 1.30rem;
    font-weight: 700;
    color: #F8FAFC;
    margin-top: 3px;
}

.rr-sidebar-plaque {
    margin-top: 12px;
    padding: 12px 14px;
    border-radius: 12px;
    border: 1px solid rgba(201, 169, 110, 0.38);
    background: linear-gradient(135deg, rgba(201, 169, 110, 0.12) 0%, rgba(12, 15, 22, 0.90) 100%);
    text-align: center;
}

.rr-sidebar-plaque-top {
    font-size: 0.62rem;
    letter-spacing: 0.16em;
    text-transform: uppercase;
    color: #B4C0D2;
}

.rr-sidebar-plaque-name {
    font-size: 0.92rem;
    font-weight: 700;
    letter-spacing: 0.10em;
    text-transform: uppercase;
    color: #F5DDA9;
    margin-top: 3px;
}

/* Tabs */
.stTabs [data-baseweb="tab-list"] {
    gap: 8px;
    flex-wrap: wrap;
    border-bottom: 1px solid rgba(201, 169, 110, 0.25);
    padding-bottom: 6px;
}

.stTabs [data-baseweb="tab"] {
    background: rgba(255, 255, 255, 0.04);
    border-radius: 8px;
    padding: 8px 15px;
    font-size: 0.76rem;
    font-weight: 600;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    color: #B4C0D2;
}

.stTabs [aria-selected="true"] {
    background: rgba(201, 169, 110, 0.20) !important;
    color: #F7E3B4 !important;
    border: 1px solid rgba(201, 169, 110, 0.60);
}
</style>
"""


def _health_pill_class(health: str) -> str:
    return {
        "HEALTHY": "rr-pill-healthy",
        "WARNING": "rr-pill-warning",
        "CRITICAL": "rr-pill-critical",
        "DEGRADED": "rr-pill-degraded",
    }.get(health, "rr-pill-gold")


def render_cockpit_header(
    scenario_name: str,
    health: str,
    exec_ms: float,
    validation_passed: Optional[bool],
) -> str:
    health_cls = _health_pill_class(health)
    if validation_passed is None:
        sil_badge = '<span class="rr-pill rr-pill-gold">CUSTOM FAULT INJECTION</span>'
    elif validation_passed:
        sil_badge = '<span class="rr-pill rr-pill-healthy">SIL ASSERTION: PASS</span>'
    else:
        sil_badge = '<span class="rr-pill rr-pill-critical">SIL ASSERTION: FAIL</span>'

    return (
        '<div class="rr-header">'
        '<div class="rr-brand">'
        '<svg width="44" height="44" viewBox="0 0 44 44" fill="none" xmlns="http://www.w3.org/2000/svg">'
        '<rect x="2" y="2" width="40" height="40" rx="10" stroke="#C9A96E" stroke-width="1.5" fill="rgba(201,169,110,0.12)"/>'
        '<circle cx="22" cy="22" r="12" stroke="#E8CCA0" stroke-width="1.4"/>'
        '<circle cx="22" cy="22" r="7" stroke="#C9A96E" stroke-width="1" stroke-dasharray="2 2"/>'
        '<path d="M22 6V12M22 32V38M6 22H12M32 22H38" stroke="#E8CCA0" stroke-width="1.6" stroke-linecap="round"/>'
        '<circle cx="22" cy="22" r="3" fill="#E8CCA0"/>'
        '</svg>'
        '<div>'
        '<div class="rr-title">Powertrain SIL Verification Cockpit</div>'
        f'<div class="rr-subtitle">Diesel ECU Telemetry · Compiled C11 Binary · Scenario: {scenario_name}</div>'
        '</div>'
        '</div>'
        '<div class="rr-pill-row">'
        f'<span class="rr-pill rr-pill-gold">EXEC {exec_ms:.2f} MS</span>'
        f'<span class="rr-pill {health_cls}">HEALTH: {health}</span>'
        f'{sil_badge}'
        '</div>'
        '</div>'
    )


def render_run_summary_strip(
    peak_rpm: float,
    peak_temp: float,
    min_oil_running: float,
    faults_seen_count: int,
) -> str:
    oil_display = f"{min_oil_running:.0f} kPa" if min_oil_running < 9999.0 else "N/A"
    return (
        '<div class="rr-kpi-grid">'
        f'<div class="rr-kpi-box"><div class="rr-kpi-label">Peak Engine Speed</div><div class="rr-kpi-val">{peak_rpm:.0f} <span style="font-size:0.78rem;color:#94A3B8;">RPM</span></div></div>'
        f'<div class="rr-kpi-box"><div class="rr-kpi-label">Peak Coolant Temp</div><div class="rr-kpi-val">{peak_temp:.1f} <span style="font-size:0.78rem;color:#94A3B8;">°C</span></div></div>'
        f'<div class="rr-kpi-box"><div class="rr-kpi-label">Min Running Oil Press.</div><div class="rr-kpi-val">{oil_display}</div></div>'
        f'<div class="rr-kpi-box"><div class="rr-kpi-label">Distinct Faults Raised</div><div class="rr-kpi-val" style="color:{"#FCA5A5" if faults_seen_count else "#6EE7B7"};">{faults_seen_count}</div></div>'
        '</div>'
    )


def render_state_rail(current_state: str) -> str:
    states = ["OFF", "STARTING", "IDLE", "NORMAL_LOAD", "HIGH_LOAD", "SHUTDOWN"]
    nodes = []
    for st_name in states:
        if st_name == current_state:
            nodes.append(
                f'<div class="rr-state-node rr-state-node-active">'
                f'<span style="color:#F5DDA9;">●</span> {st_name}</div>'
            )
        else:
            nodes.append(f'<div class="rr-state-node">{st_name}</div>')
    return (
        '<div class="rr-panel">'
        '<div class="rr-section-label">Embedded C Finite State Machine</div>'
        f'<div class="rr-state-rail">{"".join(nodes)}</div>'
        '</div>'
    )


def _polar_xy(cx: float, cy: float, r: float, angle_deg: float) -> Tuple[float, float]:
    rad = math.radians(angle_deg)
    return cx + r * math.cos(rad), cy + r * math.sin(rad)


def _arc_path(cx: float, cy: float, r: float, start_deg: float, end_deg: float) -> str:
    x1, y1 = _polar_xy(cx, cy, r, start_deg)
    x2, y2 = _polar_xy(cx, cy, r, end_deg)
    large_arc = 1 if abs(end_deg - start_deg) > 180.0 else 0
    return f"M {x1:.2f} {y1:.2f} A {r:.2f} {r:.2f} 0 {large_arc} 1 {x2:.2f} {y2:.2f}"


def render_svg_gauge(
    label: str,
    value: float,
    unit: str,
    min_val: float,
    max_val: float,
    warn_val: float,
    crit_val: float,
    low_is_bad: bool = False,
    sensor_status: str = "OK",
    decimals: int = 0,
    standby_reason: Optional[str] = None,
) -> str:
    """Render an automotive-grade radial SVG gauge with tick marks, threshold zones, and needle."""
    clamped = max(min_val, min(max_val, value))
    span = max(1e-9, max_val - min_val)
    frac = (clamped - min_val) / span

    start_deg = 150.0
    sweep_deg = 240.0
    end_deg = start_deg + sweep_deg
    val_deg = start_deg + sweep_deg * max(0.02, frac)

    if sensor_status != "OK":
        arc_color, status_text, status_color = "#60A5FA", sensor_status, "#93C5FD"
    elif standby_reason is not None:
        arc_color, status_text, status_color = "#64748B", standby_reason, "#CBD5E1"
    elif low_is_bad:
        if value <= crit_val:
            arc_color, status_text, status_color = "#EF4444", "CRITICAL", "#FCA5A5"
        elif value <= warn_val:
            arc_color, status_text, status_color = "#F59E0B", "WARNING", "#FCD34D"
        else:
            arc_color, status_text, status_color = "#DFC086", "NOMINAL", "#6EE7B7"
    else:
        if value >= crit_val:
            arc_color, status_text, status_color = "#EF4444", "CRITICAL", "#FCA5A5"
        elif value >= warn_val:
            arc_color, status_text, status_color = "#F59E0B", "WARNING", "#FCD34D"
        else:
            arc_color, status_text, status_color = "#DFC086", "NOMINAL", "#6EE7B7"

    cx, cy, r = 80.0, 72.0, 54.0
    bg_path = _arc_path(cx, cy, r, start_deg, end_deg)
    fg_path = _arc_path(cx, cy, r, start_deg, val_deg)

    # Outer threshold warning band
    if low_is_bad:
        warn_frac = max(0.0, min(1.0, (warn_val - min_val) / span))
        zone_path = _arc_path(cx, cy, r + 9.0, start_deg, start_deg + sweep_deg * max(0.03, warn_frac))
    else:
        warn_frac = max(0.0, min(1.0, (warn_val - min_val) / span))
        zone_path = _arc_path(cx, cy, r + 9.0, start_deg + sweep_deg * warn_frac, end_deg)

    # Dial tick marks (9 major ticks across 240 deg)
    ticks_svg = []
    for i in range(9):
        t_deg = start_deg + (sweep_deg * i / 8.0)
        x1, y1 = _polar_xy(cx, cy, r - 11.0, t_deg)
        x2, y2 = _polar_xy(cx, cy, r - 6.5, t_deg)
        ticks_svg.append(
            f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
            'stroke="rgba(180,192,210,0.35)" stroke-width="1.2" stroke-linecap="round"/>'
        )

    # Pointer pip on active arc
    nx, ny = _polar_xy(cx, cy, r, start_deg + sweep_deg * frac)
    formatted_val = f"{value:.{decimals}f}"

    return (
        '<div class="rr-gauge-card">'
        f'<div class="rr-gauge-title">{label}</div>'
        '<svg width="100%" viewBox="0 0 160 130" xmlns="http://www.w3.org/2000/svg">'
        f'<path d="{zone_path}" fill="none" stroke="rgba(239,68,68,0.42)" stroke-width="2.5" stroke-linecap="round"/>'
        f'<path d="{bg_path}" fill="none" stroke="rgba(148,163,184,0.18)" stroke-width="9" stroke-linecap="round"/>'
        f'<path d="{fg_path}" fill="none" stroke="{arc_color}" stroke-width="9" stroke-linecap="round"/>'
        f'{"".join(ticks_svg)}'
        f'<circle cx="{nx:.2f}" cy="{ny:.2f}" r="4.5" fill="#FFFDF8" stroke="{arc_color}" stroke-width="2"/>'
        f'<text x="80" y="72" text-anchor="middle" fill="#F8FAFC" font-family="JetBrains Mono, monospace" font-size="21" font-weight="700">{formatted_val}</text>'
        f'<text x="80" y="90" text-anchor="middle" fill="#B4C0D2" font-family="Inter, sans-serif" font-size="10" font-weight="600" letter-spacing="1.4">{unit}</text>'
        f'<text x="28" y="121" text-anchor="middle" fill="#94A3B8" font-family="JetBrains Mono, monospace" font-size="9">{int(min_val)}</text>'
        f'<text x="132" y="121" text-anchor="middle" fill="#94A3B8" font-family="JetBrains Mono, monospace" font-size="9">{int(max_val)}</text>'
        '</svg>'
        f'<div class="rr-gauge-footer" style="color:{status_color};">● {status_text}</div>'
        '</div>'
    )


def render_sensor_health_strip(sensor_health: dict[str, str]) -> str:
    cards = []
    color_map = {
        "OK": ("#6EE7B7", "rgba(52, 211, 153, 0.38)"),
        "DISCONNECTED": ("#FCA5A5", "rgba(248, 113, 113, 0.58)"),
        "OUT_OF_RANGE": ("#FCD34D", "rgba(251, 191, 36, 0.58)"),
        "STUCK": ("#93C5FD", "rgba(96, 165, 250, 0.58)"),
    }
    for ch, st_val in sensor_health.items():
        dot_color, border_col = color_map.get(st_val, ("#CBD5E1", "rgba(148,163,184,0.24)"))
        cards.append(
            f'<div class="rr-sensor-card" style="border-color:{border_col};">'
            f'<span class="rr-sensor-name">{ch}</span>'
            f'<span class="rr-sensor-status" style="color:{dot_color};">● {st_val}</span>'
            '</div>'
        )
    return f'<div class="rr-sensor-grid">{"".join(cards)}</div>'


def build_altair_chart(
    df: pd.DataFrame,
    y_col: str,
    title: str,
    color: str,
    y_domain: Optional[Tuple[float, float]] = None,
    warn_line: Optional[float] = None,
    crit_line: Optional[float] = None,
    inspected_tick: Optional[int] = None,
) -> alt.LayerChart:
    """Create a dark-luxury Altair telemetry chart with clipped area fill & threshold rules."""
    max_tick = int(df["tick"].max()) if not df.empty else 10
    x_scale = alt.Scale(domain=[1, max_tick])
    y_scale = alt.Scale(domain=list(y_domain)) if y_domain else alt.Undefined
    y_floor = float(y_domain[0]) if y_domain else 0.0

    x_enc = alt.X(
        "tick:Q",
        title="Simulation Tick",
        scale=x_scale,
        axis=alt.Axis(
            gridColor="#1B2230",
            labelColor="#B4C0D2",
            titleColor="#B4C0D2",
            tickMinStep=10,
        ),
    )
    y_enc = alt.Y(
        f"{y_col}:Q",
        title=title,
        scale=y_scale,
        axis=alt.Axis(gridColor="#1B2230", labelColor="#B4C0D2", titleColor="#B4C0D2"),
    )

    chart_df = df.copy()
    chart_df["_y_base"] = y_floor

    area = (
        alt.Chart(chart_df)
        .mark_area(opacity=0.20, color=color, clip=True)
        .encode(
            x=x_enc,
            y=y_enc,
            y2=alt.Y2("_y_base:Q"),
        )
    )

    line = (
        alt.Chart(chart_df)
        .mark_line(strokeWidth=2.5, color=color, clip=True)
        .encode(
            x=x_enc,
            y=y_enc,
            tooltip=["tick:Q", "time_s:Q", "state:N", alt.Tooltip(f"{y_col}:Q", format=".2f")],
        )
    )

    layers = [area, line]

    if warn_line is not None:
        rule_df = pd.DataFrame({"y": [warn_line]})
        layers.append(
            alt.Chart(rule_df)
            .mark_rule(color="#F59E0B", strokeDash=[5, 4], strokeWidth=1.4, clip=True)
            .encode(y="y:Q")
        )

    if crit_line is not None:
        rule_df = pd.DataFrame({"y": [crit_line]})
        layers.append(
            alt.Chart(rule_df)
            .mark_rule(color="#EF4444", strokeDash=[4, 4], strokeWidth=1.4, clip=True)
            .encode(y="y:Q")
        )

    if inspected_tick is not None:
        cursor_df = chart_df[chart_df["tick"] == inspected_tick]
        if not cursor_df.empty:
            layers.append(
                alt.Chart(cursor_df)
                .mark_rule(color="#E5C88E", strokeWidth=1.6, opacity=0.80)
                .encode(x=alt.X("tick:Q", scale=x_scale))
            )

    return (
        alt.layer(*layers)
        .properties(height=210, background="transparent")
        .configure_view(strokeWidth=0)
    )
