#include "fault_manager.h"
#include "sensor_interface.h"

#include <stddef.h>

typedef struct {
    FaultId_t id;
    const char *code;
    const char *description;
    const char *detection_condition;
    const char *recovery_condition;
    FaultSeverity_t default_severity;
} FaultCatalogDef_t;

static const FaultCatalogDef_t FAULT_CATALOG[FAULT_COUNT] = {
    {
        FAULT_COOLANT_OVERHEAT,
        "FLT_001",
        "Coolant Overheating",
        "coolant_temp >= warn_c (WARNING) or >= crit_c (CRITICAL)",
        "coolant_temp <= recover_c",
        FAULT_SEV_WARNING
    },
    {
        FAULT_LOW_OIL_PRESSURE,
        "FLT_002",
        "Low Oil Pressure",
        "rpm >= min_rpm && oil_pressure <= warn_kpa (WARNING) or <= crit_kpa (CRITICAL)",
        "oil_pressure >= recover_kpa || engine OFF",
        FAULT_SEV_WARNING
    },
    {
        FAULT_LOW_BATTERY,
        "FLT_003",
        "Low Battery Voltage",
        "battery_voltage <= crit_v (CRITICAL) or (!STARTING && <= warn_v)",
        "battery_voltage >= recover_v",
        FAULT_SEV_WARNING
    },
    {
        FAULT_OVERSPEED,
        "FLT_004",
        "Engine Overspeed",
        "rpm > warn_rpm (WARNING) or >= crit_rpm (CRITICAL)",
        "rpm <= recover_rpm",
        FAULT_SEV_WARNING
    },
    {
        FAULT_SENSOR_DISCONNECT,
        "FLT_005",
        "Sensor Disconnection",
        "Any sensor channel missing for >= disconnect_ticks",
        "All sensor channels present and valid",
        FAULT_SEV_CRITICAL
    },
    {
        FAULT_INVALID_SENSOR,
        "FLT_006",
        "Invalid Sensor Data",
        "Any sensor channel outside physical bounds or NaN/Inf",
        "All sensor channels within physical bounds",
        FAULT_SEV_WARNING
    },
    {
        FAULT_STUCK_SENSOR,
        "FLT_007",
        "Stuck Sensor",
        "Sensor reading unchanged while running for >= stuck_ticks",
        "Sensor reading resumes normal variation",
        FAULT_SEV_WARNING
    },
    {
        FAULT_ABNORMAL_LOAD,
        "FLT_008",
        "Abnormal Engine Load",
        "load_pct > overload_pct or (non-load state && load_pct > idle_max_pct)",
        "load_pct <= recover_pct and consistent with state",
        FAULT_SEV_WARNING
    }
};

void fault_manager_init(FaultManager_t *fm) {
    if (!fm) {
        return;
    }
    for (int i = 0; i < FAULT_COUNT; ++i) {
        fm->entries[i].id = FAULT_CATALOG[i].id;
        fm->entries[i].code = FAULT_CATALOG[i].code;
        fm->entries[i].description = FAULT_CATALOG[i].description;
        fm->entries[i].detection_condition = FAULT_CATALOG[i].detection_condition;
        fm->entries[i].recovery_condition = FAULT_CATALOG[i].recovery_condition;
        fm->entries[i].severity = FAULT_CATALOG[i].default_severity;
        fm->entries[i].active = false;
        fm->entries[i].ever_triggered = false;
        fm->entries[i].detect_streak = 0U;
        fm->entries[i].recover_streak = 0U;
        fm->entries[i].trigger_count = 0U;
    }
}

static bool channel_usable(const SensorState_t *sensors, SensorChannelId_t ch) {
    return (sensors->health[ch] != SENSOR_DISCONNECTED &&
            sensors->health[ch] != SENSOR_OUT_OF_RANGE &&
            sensors->has_valid_sample[ch]);
}

static void update_fault_state(
    FaultEntry_t *entry,
    bool cond_detected,
    bool cond_recovered,
    FaultSeverity_t candidate_sev,
    uint32_t detect_threshold,
    uint32_t recover_threshold
) {
    if (cond_detected) {
        entry->detect_streak++;
        entry->recover_streak = 0U;
        if (entry->detect_streak >= detect_threshold) {
            if (!entry->active) {
                entry->active = true;
                entry->ever_triggered = true;
                entry->trigger_count++;
            }
            entry->severity = candidate_sev;
        } else if (entry->active && candidate_sev > entry->severity) {
            entry->severity = candidate_sev;
        }
    } else {
        entry->detect_streak = 0U;
        if (entry->active && cond_recovered) {
            entry->recover_streak++;
            if (entry->recover_streak >= recover_threshold) {
                entry->active = false;
                entry->recover_streak = 0U;
            }
        } else {
            entry->recover_streak = 0U;
        }
    }
}

void fault_manager_evaluate(
    FaultManager_t *fm,
    const SensorState_t *sensors,
    EngineState_t engine_state,
    const MonitorConfig_t *cfg
) {
    if (!fm || !sensors || !cfg) {
        return;
    }

    const uint32_t det_ticks = (cfg->debounce_detect_ticks > 0U) ? cfg->debounce_detect_ticks : 1U;
    const uint32_t rec_ticks = (cfg->debounce_recover_ticks > 0U) ? cfg->debounce_recover_ticks : 1U;

    /* FLT_001: Coolant Overheating */
    {
        bool det = false;
        bool rec = false;
        FaultSeverity_t sev = FAULT_SEV_WARNING;
        if (channel_usable(sensors, SENSOR_COOLANT_TEMP)) {
            double temp = sensors->raw_value[SENSOR_COOLANT_TEMP];
            if (temp >= cfg->coolant_temp_crit_c) {
                det = true;
                sev = FAULT_SEV_CRITICAL;
            } else if (temp >= cfg->coolant_temp_warn_c) {
                det = true;
                sev = FAULT_SEV_WARNING;
            } else if (temp <= cfg->coolant_temp_recover_c) {
                rec = true;
            }
        }
        update_fault_state(&fm->entries[FAULT_COOLANT_OVERHEAT], det, rec, sev, det_ticks, rec_ticks);
    }

    /* FLT_002: Low Oil Pressure */
    {
        bool det = false;
        bool rec = false;
        FaultSeverity_t sev = FAULT_SEV_WARNING;
        if (channel_usable(sensors, SENSOR_OIL_PRESSURE) && channel_usable(sensors, SENSOR_RPM)) {
            double oil = sensors->raw_value[SENSOR_OIL_PRESSURE];
            double rpm = sensors->raw_value[SENSOR_RPM];
            if (rpm >= cfg->oil_pressure_min_rpm) {
                if (oil <= cfg->oil_pressure_crit_kpa) {
                    det = true;
                    sev = FAULT_SEV_CRITICAL;
                } else if (oil <= cfg->oil_pressure_warn_kpa) {
                    det = true;
                    sev = FAULT_SEV_WARNING;
                } else if (oil >= cfg->oil_pressure_recover_kpa) {
                    rec = true;
                }
            } else if (engine_state == ENGINE_STATE_OFF) {
                rec = true;
            }
        }
        update_fault_state(&fm->entries[FAULT_LOW_OIL_PRESSURE], det, rec, sev, det_ticks, rec_ticks);
    }

    /* FLT_003: Low Battery Voltage */
    {
        bool det = false;
        bool rec = false;
        FaultSeverity_t sev = FAULT_SEV_WARNING;
        if (channel_usable(sensors, SENSOR_BATTERY_VOLTAGE)) {
            double vbat = sensors->raw_value[SENSOR_BATTERY_VOLTAGE];
            if (vbat <= cfg->battery_voltage_crit_v) {
                det = true;
                sev = FAULT_SEV_CRITICAL;
            } else if (engine_state != ENGINE_STATE_STARTING && vbat <= cfg->battery_voltage_warn_v) {
                det = true;
                sev = FAULT_SEV_WARNING;
            } else if (vbat >= cfg->battery_voltage_recover_v) {
                rec = true;
            }
        }
        update_fault_state(&fm->entries[FAULT_LOW_BATTERY], det, rec, sev, det_ticks, rec_ticks);
    }

    /* FLT_004: Engine Overspeed */
    {
        bool det = false;
        bool rec = false;
        FaultSeverity_t sev = FAULT_SEV_WARNING;
        if (channel_usable(sensors, SENSOR_RPM)) {
            double rpm = sensors->raw_value[SENSOR_RPM];
            if (rpm >= cfg->overspeed_crit_rpm) {
                det = true;
                sev = FAULT_SEV_CRITICAL;
            } else if (rpm > cfg->overspeed_warn_rpm) {
                det = true;
                sev = FAULT_SEV_WARNING;
            } else if (rpm <= cfg->overspeed_recover_rpm) {
                rec = true;
            }
        }
        update_fault_state(&fm->entries[FAULT_OVERSPEED], det, rec, sev, det_ticks, rec_ticks);
    }

    /* FLT_005: Sensor Disconnection (already debounced in sensor_interface by disconnect_ticks) */
    {
        bool det = sensor_interface_any_disconnected(sensors);
        update_fault_state(&fm->entries[FAULT_SENSOR_DISCONNECT], det, !det, FAULT_SEV_CRITICAL, 1U, rec_ticks);
    }

    /* FLT_006: Invalid Sensor Data */
    {
        bool det = sensor_interface_any_out_of_range(sensors);
        update_fault_state(&fm->entries[FAULT_INVALID_SENSOR], det, !det, FAULT_SEV_WARNING, 1U, rec_ticks);
    }

    /* FLT_007: Stuck Sensor (already debounced in sensor_interface by stuck_ticks) */
    {
        bool det = sensor_interface_any_stuck(sensors);
        update_fault_state(&fm->entries[FAULT_STUCK_SENSOR], det, !det, FAULT_SEV_WARNING, 1U, rec_ticks);
    }

    /* FLT_008: Abnormal Engine Load */
    {
        bool det = false;
        bool rec = false;
        FaultSeverity_t sev = FAULT_SEV_WARNING;
        if (channel_usable(sensors, SENSOR_LOAD_PCT)) {
            double load = sensors->raw_value[SENSOR_LOAD_PCT];
            bool non_load_state = (engine_state == ENGINE_STATE_OFF ||
                                   engine_state == ENGINE_STATE_STARTING ||
                                   engine_state == ENGINE_STATE_IDLE);
            if (load > cfg->abnormal_load_overload_pct) {
                det = true;
                sev = (load > cfg->abnormal_load_overload_pct + 10.0)
                          ? FAULT_SEV_CRITICAL
                          : FAULT_SEV_WARNING;
            } else if (non_load_state && load > cfg->abnormal_load_idle_max_pct) {
                det = true;
                sev = FAULT_SEV_WARNING;
            } else if (load <= cfg->abnormal_load_recover_pct &&
                       (!non_load_state || load <= cfg->abnormal_load_idle_max_pct)) {
                rec = true;
            }
        }
        update_fault_state(&fm->entries[FAULT_ABNORMAL_LOAD], det, rec, sev, det_ticks, rec_ticks);
    }
}

void fault_manager_clear(FaultManager_t *fm, bool force_clear_active) {
    if (!fm) {
        return;
    }
    for (int i = 0; i < FAULT_COUNT; ++i) {
        if (force_clear_active) {
            fm->entries[i].active = false;
            fm->entries[i].detect_streak = 0U;
            fm->entries[i].recover_streak = 0U;
        }
    }
}

uint32_t fault_manager_active_count(const FaultManager_t *fm) {
    if (!fm) return 0U;
    uint32_t count = 0U;
    for (int i = 0; i < FAULT_COUNT; ++i) {
        if (fm->entries[i].active) count++;
    }
    return count;
}

bool fault_manager_has_warning(const FaultManager_t *fm) {
    if (!fm) return false;
    for (int i = 0; i < FAULT_COUNT; ++i) {
        if (fm->entries[i].active && fm->entries[i].severity >= FAULT_SEV_WARNING) {
            return true;
        }
    }
    return false;
}

bool fault_manager_has_critical(const FaultManager_t *fm) {
    if (!fm) return false;
    for (int i = 0; i < FAULT_COUNT; ++i) {
        if (fm->entries[i].active && fm->entries[i].severity == FAULT_SEV_CRITICAL) {
            return true;
        }
    }
    return false;
}
