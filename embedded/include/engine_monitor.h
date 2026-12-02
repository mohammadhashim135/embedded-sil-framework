#ifndef ENGINE_MONITOR_H
#define ENGINE_MONITOR_H

#include "engine_types.h"
#include "fault_manager.h"
#include "sensor_interface.h"
#include "state_manager.h"

#ifdef __cplusplus
extern "C" {
#endif

typedef struct {
    MonitorConfig_t config;
    SensorState_t sensors;
    StateManager_t state_mgr;
    FaultManager_t fault_mgr;
} EngineMonitor_t;

void engine_monitor_default_config(MonitorConfig_t *cfg);

void engine_monitor_init(EngineMonitor_t *mon, const MonitorConfig_t *cfg);

void engine_monitor_step(
    EngineMonitor_t *mon,
    const SilInputFrame_t *input,
    MonitorOutput_t *output
);

#ifdef __cplusplus
}
#endif

#endif /* ENGINE_MONITOR_H */
