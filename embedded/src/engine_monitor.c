#include "engine_monitor.h"

#include <string.h>

void engine_monitor_default_config(MonitorConfig_t *cfg) {
    if (!cfg) {
        return;
    }
    memset(cfg, 0, sizeof(*cfg));

    cfg->coolant_temp_warn_c = 100.0;
    cfg->coolant_temp_crit_c = 108.0;
    cfg->coolant_temp_recover_c = 92.0;

    cfg->oil_pressure_warn_kpa = 200.0;
    cfg->oil_pressure_crit_kpa = 120.0;
    cfg->oil_pressure_recover_kpa = 240.0;
    cfg->oil_pressure_min_rpm = 600.0;

    cfg->battery_voltage_warn_v = 22.0;
    cfg->battery_voltage_crit_v = 19.0;
    cfg->battery_voltage_recover_v = 24.5;

    cfg->overspeed_warn_rpm = 1650.0;
    cfg->overspeed_crit_rpm = 1725.0;
    cfg->overspeed_recover_rpm = 1550.0;

    cfg->abnormal_load_overload_pct = 100.0;
    cfg->abnormal_load_idle_max_pct = 25.0;
    cfg->abnormal_load_recover_pct = 95.0;

    cfg->debounce_detect_ticks = 3U;
    cfg->debounce_recover_ticks = 3U;
    cfg->disconnect_ticks = 2U;
    cfg->stuck_ticks = 8U;
    cfg->stuck_epsilon = 0.0001;
    cfg->ema_alpha = 0.65;

    cfg->bounds[SENSOR_RPM]             = (SensorBounds_t){0.0, 4000.0};
    cfg->bounds[SENSOR_COOLANT_TEMP]    = (SensorBounds_t){-40.0, 200.0};
    cfg->bounds[SENSOR_OIL_PRESSURE]    = (SensorBounds_t){0.0, 1000.0};
    cfg->bounds[SENSOR_BATTERY_VOLTAGE] = (SensorBounds_t){0.0, 40.0};
    cfg->bounds[SENSOR_LOAD_PCT]        = (SensorBounds_t){0.0, 150.0};
}

void engine_monitor_init(EngineMonitor_t *mon, const MonitorConfig_t *cfg) {
    if (!mon) {
        return;
    }
    if (cfg) {
        mon->config = *cfg;
    } else {
        engine_monitor_default_config(&mon->config);
    }
    sensor_interface_init(&mon->sensors);
    state_manager_init(&mon->state_mgr);
    fault_manager_init(&mon->fault_mgr);
}

void engine_monitor_step(
    EngineMonitor_t *mon,
    const SilInputFrame_t *input,
    MonitorOutput_t *output
) {
    if (!mon || !input || !output) {
        return;
    }

    if (input->clear_faults) {
        fault_manager_clear(&mon->fault_mgr, true);
    }

    bool prev_shutdown = fault_manager_has_critical(&mon->fault_mgr);

    sensor_interface_process(
        &mon->sensors,
        input->sensors,
        &mon->config,
        mon->state_mgr.current_state
    );

    EngineState_t state = state_manager_update(
        &mon->state_mgr,
        &mon->sensors,
        prev_shutdown
    );

    fault_manager_evaluate(
        &mon->fault_mgr,
        &mon->sensors,
        state,
        &mon->config
    );

    bool has_crit = fault_manager_has_critical(&mon->fault_mgr);
    bool has_warn = fault_manager_has_warning(&mon->fault_mgr);
    bool sensor_deg = sensor_interface_any_degraded(&mon->sensors);

    EngineHealth_t health = HEALTH_HEALTHY;
    if (has_crit) {
        health = HEALTH_CRITICAL;
    } else if (has_warn) {
        health = HEALTH_WARNING;
    } else if (sensor_deg) {
        health = HEALTH_DEGRADED;
    }

    output->tick = input->tick;
    output->state = state;
    output->health = health;
    output->warning = has_warn;
    output->shutdown_requested = has_crit;
    output->active_fault_count = fault_manager_active_count(&mon->fault_mgr);

    for (int i = 0; i < SENSOR_COUNT; ++i) {
        output->filtered[i] = mon->sensors.filtered_value[i];
        output->sensor_health[i] = mon->sensors.health[i];
    }
    for (int i = 0; i < FAULT_COUNT; ++i) {
        output->faults[i] = mon->fault_mgr.entries[i];
    }
}
