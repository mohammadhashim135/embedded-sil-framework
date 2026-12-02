#include "sensor_interface.h"

#include <math.h>
#include <stddef.h>

const char *engine_state_to_str(EngineState_t state) {
    switch (state) {
        case ENGINE_STATE_OFF:         return "OFF";
        case ENGINE_STATE_STARTING:    return "STARTING";
        case ENGINE_STATE_IDLE:        return "IDLE";
        case ENGINE_STATE_NORMAL_LOAD: return "NORMAL_LOAD";
        case ENGINE_STATE_HIGH_LOAD:   return "HIGH_LOAD";
        case ENGINE_STATE_SHUTDOWN:    return "SHUTDOWN";
        default:                       return "UNKNOWN";
    }
}

const char *engine_health_to_str(EngineHealth_t health) {
    switch (health) {
        case HEALTH_HEALTHY:  return "HEALTHY";
        case HEALTH_DEGRADED: return "DEGRADED";
        case HEALTH_WARNING:  return "WARNING";
        case HEALTH_CRITICAL: return "CRITICAL";
        default:              return "UNKNOWN";
    }
}

const char *sensor_channel_to_str(SensorChannelId_t ch) {
    switch (ch) {
        case SENSOR_RPM:             return "rpm";
        case SENSOR_COOLANT_TEMP:    return "coolant_temp";
        case SENSOR_OIL_PRESSURE:    return "oil_pressure";
        case SENSOR_BATTERY_VOLTAGE: return "battery_voltage";
        case SENSOR_LOAD_PCT:        return "load_pct";
        default:                     return "unknown";
    }
}

const char *sensor_health_to_str(SensorHealth_t health) {
    switch (health) {
        case SENSOR_OK:           return "OK";
        case SENSOR_DISCONNECTED: return "DISCONNECTED";
        case SENSOR_OUT_OF_RANGE: return "OUT_OF_RANGE";
        case SENSOR_STUCK:        return "STUCK";
        default:                  return "UNKNOWN";
    }
}

const char *fault_severity_to_str(FaultSeverity_t sev) {
    switch (sev) {
        case FAULT_SEV_INFO:     return "INFO";
        case FAULT_SEV_WARNING:  return "WARNING";
        case FAULT_SEV_CRITICAL: return "CRITICAL";
        default:                 return "UNKNOWN";
    }
}

void sensor_interface_init(SensorState_t *state) {
    if (!state) {
        return;
    }
    for (int i = 0; i < SENSOR_COUNT; ++i) {
        state->raw_value[i] = 0.0;
        state->filtered_value[i] = 0.0;
        state->present[i] = false;
        state->has_valid_sample[i] = false;
        state->health[i] = SENSOR_OK;
        state->disconnect_streak[i] = 0U;
        state->stuck_streak[i] = 0U;
        state->prev_raw_value[i] = 0.0;
        state->has_prev_raw[i] = false;
    }
}

static bool is_running_state(EngineState_t st) {
    return (st == ENGINE_STATE_IDLE ||
            st == ENGINE_STATE_NORMAL_LOAD ||
            st == ENGINE_STATE_HIGH_LOAD);
}

void sensor_interface_process(
    SensorState_t *state,
    const RawSensorInput_t inputs[SENSOR_COUNT],
    const MonitorConfig_t *cfg,
    EngineState_t engine_state
) {
    if (!state || !inputs || !cfg) {
        return;
    }

    double alpha = cfg->ema_alpha;
    if (alpha <= 0.0 || alpha > 1.0) {
        alpha = 0.65;
    }

    for (int i = 0; i < SENSOR_COUNT; ++i) {
        state->present[i] = inputs[i].present;
        double val = inputs[i].value;

        if (!inputs[i].present) {
            state->disconnect_streak[i]++;
            state->stuck_streak[i] = 0U;
            state->has_prev_raw[i] = false;
            if (state->disconnect_streak[i] >= cfg->disconnect_ticks) {
                state->health[i] = SENSOR_DISCONNECTED;
            }
            continue;
        }

        state->disconnect_streak[i] = 0U;

        const SensorBounds_t bounds = cfg->bounds[i];
        if (isnan(val) || isinf(val) || val < bounds.min_val || val > bounds.max_val) {
            state->raw_value[i] = val;
            state->stuck_streak[i] = 0U;
            state->has_prev_raw[i] = false;
            state->health[i] = SENSOR_OUT_OF_RANGE;
            continue;
        }

        state->raw_value[i] = val;

        bool check_stuck = (cfg->stuck_ticks > 0U && is_running_state(engine_state));
        if (i == SENSOR_LOAD_PCT && engine_state == ENGINE_STATE_IDLE && fabs(val) <= cfg->stuck_epsilon) {
            check_stuck = false;
        }

        if (check_stuck) {
            if (state->has_prev_raw[i] && fabs(val - state->prev_raw_value[i]) <= cfg->stuck_epsilon) {
                state->stuck_streak[i]++;
            } else {
                state->stuck_streak[i] = 0U;
            }
        } else {
            state->stuck_streak[i] = 0U;
        }

        state->prev_raw_value[i] = val;
        state->has_prev_raw[i] = true;

        if (cfg->stuck_ticks > 0U && state->stuck_streak[i] >= cfg->stuck_ticks) {
            state->health[i] = SENSOR_STUCK;
        } else {
            state->health[i] = SENSOR_OK;
        }

        if (!state->has_valid_sample[i]) {
            state->filtered_value[i] = val;
            state->has_valid_sample[i] = true;
        } else {
            state->filtered_value[i] = alpha * val + (1.0 - alpha) * state->filtered_value[i];
        }
    }
}

bool sensor_interface_any_disconnected(const SensorState_t *state) {
    if (!state) return false;
    for (int i = 0; i < SENSOR_COUNT; ++i) {
        if (state->health[i] == SENSOR_DISCONNECTED) return true;
    }
    return false;
}

bool sensor_interface_any_out_of_range(const SensorState_t *state) {
    if (!state) return false;
    for (int i = 0; i < SENSOR_COUNT; ++i) {
        if (state->health[i] == SENSOR_OUT_OF_RANGE) return true;
    }
    return false;
}

bool sensor_interface_any_stuck(const SensorState_t *state) {
    if (!state) return false;
    for (int i = 0; i < SENSOR_COUNT; ++i) {
        if (state->health[i] == SENSOR_STUCK) return true;
    }
    return false;
}

bool sensor_interface_any_degraded(const SensorState_t *state) {
    if (!state) return false;
    for (int i = 0; i < SENSOR_COUNT; ++i) {
        if (state->health[i] != SENSOR_OK) return true;
    }
    return false;
}
