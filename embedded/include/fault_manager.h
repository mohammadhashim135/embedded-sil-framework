#ifndef FAULT_MANAGER_H
#define FAULT_MANAGER_H

#include "engine_types.h"

#ifdef __cplusplus
extern "C" {
#endif

typedef struct {
    FaultEntry_t entries[FAULT_COUNT];
} FaultManager_t;

void fault_manager_init(FaultManager_t *fm);

void fault_manager_evaluate(
    FaultManager_t *fm,
    const SensorState_t *sensors,
    EngineState_t engine_state,
    const MonitorConfig_t *cfg
);

void fault_manager_clear(FaultManager_t *fm, bool force_clear_active);

uint32_t fault_manager_active_count(const FaultManager_t *fm);
bool fault_manager_has_warning(const FaultManager_t *fm);
bool fault_manager_has_critical(const FaultManager_t *fm);

#ifdef __cplusplus
}
#endif

#endif /* FAULT_MANAGER_H */
