#ifndef STATE_MANAGER_H
#define STATE_MANAGER_H

#include "engine_types.h"

#ifdef __cplusplus
extern "C" {
#endif

typedef struct {
    EngineState_t current_state;
    EngineState_t previous_state;
    uint32_t ticks_in_state;
} StateManager_t;

void state_manager_init(StateManager_t *sm);

EngineState_t state_manager_update(
    StateManager_t *sm,
    const SensorState_t *sensors,
    bool shutdown_requested
);

#ifdef __cplusplus
}
#endif

#endif /* STATE_MANAGER_H */
