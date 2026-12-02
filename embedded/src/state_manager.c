#include "state_manager.h"

void state_manager_init(StateManager_t *sm) {
    if (!sm) {
        return;
    }
    sm->current_state = ENGINE_STATE_OFF;
    sm->previous_state = ENGINE_STATE_OFF;
    sm->ticks_in_state = 0U;
}

static bool was_running_or_shutting_down(EngineState_t st) {
    return (st == ENGINE_STATE_IDLE ||
            st == ENGINE_STATE_NORMAL_LOAD ||
            st == ENGINE_STATE_HIGH_LOAD ||
            st == ENGINE_STATE_SHUTDOWN);
}

EngineState_t state_manager_update(
    StateManager_t *sm,
    const SensorState_t *sensors,
    bool shutdown_requested
) {
    if (!sm || !sensors) {
        return ENGINE_STATE_OFF;
    }

    /* Hold previous state if RPM sensor is faulted/unavailable. */
    if (sensors->health[SENSOR_RPM] == SENSOR_DISCONNECTED ||
        sensors->health[SENSOR_RPM] == SENSOR_OUT_OF_RANGE ||
        !sensors->has_valid_sample[SENSOR_RPM]) {
        sm->ticks_in_state++;
        return sm->current_state;
    }

    double rpm = sensors->raw_value[SENSOR_RPM];
    double load = sensors->has_valid_sample[SENSOR_LOAD_PCT]
                      ? sensors->raw_value[SENSOR_LOAD_PCT]
                      : 0.0;

    EngineState_t next_state = sm->current_state;

    if (rpm < 40.0) {
        next_state = ENGINE_STATE_OFF;
    } else if (rpm < 550.0) {
        if (was_running_or_shutting_down(sm->current_state) || shutdown_requested) {
            next_state = ENGINE_STATE_SHUTDOWN;
        } else {
            next_state = ENGINE_STATE_STARTING;
        }
    } else if (rpm < 1150.0) {
        if (sm->current_state == ENGINE_STATE_SHUTDOWN && shutdown_requested) {
            next_state = ENGINE_STATE_SHUTDOWN;
        } else {
            next_state = ENGINE_STATE_IDLE;
        }
    } else {
        /* Hysteresis around 75% load threshold for NORMAL_LOAD vs HIGH_LOAD */
        if (sm->current_state == ENGINE_STATE_HIGH_LOAD) {
            next_state = (load >= 72.0) ? ENGINE_STATE_HIGH_LOAD : ENGINE_STATE_NORMAL_LOAD;
        } else {
            next_state = (load > 75.0) ? ENGINE_STATE_HIGH_LOAD : ENGINE_STATE_NORMAL_LOAD;
        }
    }

    if (next_state != sm->current_state) {
        sm->previous_state = sm->current_state;
        sm->current_state = next_state;
        sm->ticks_in_state = 1U;
    } else {
        sm->ticks_in_state++;
    }

    return sm->current_state;
}
