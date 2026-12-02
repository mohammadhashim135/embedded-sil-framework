#ifndef SENSOR_INTERFACE_H
#define SENSOR_INTERFACE_H

#include "engine_types.h"

#ifdef __cplusplus
extern "C" {
#endif

void sensor_interface_init(SensorState_t *state);

void sensor_interface_process(
    SensorState_t *state,
    const RawSensorInput_t inputs[SENSOR_COUNT],
    const MonitorConfig_t *cfg,
    EngineState_t engine_state
);

bool sensor_interface_any_disconnected(const SensorState_t *state);
bool sensor_interface_any_out_of_range(const SensorState_t *state);
bool sensor_interface_any_stuck(const SensorState_t *state);
bool sensor_interface_any_degraded(const SensorState_t *state);

#ifdef __cplusplus
}
#endif

#endif /* SENSOR_INTERFACE_H */
