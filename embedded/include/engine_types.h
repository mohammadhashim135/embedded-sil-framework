#ifndef ENGINE_TYPES_H
#define ENGINE_TYPES_H

#include <stdbool.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef enum {
    ENGINE_STATE_OFF = 0,
    ENGINE_STATE_STARTING,
    ENGINE_STATE_IDLE,
    ENGINE_STATE_NORMAL_LOAD,
    ENGINE_STATE_HIGH_LOAD,
    ENGINE_STATE_SHUTDOWN
} EngineState_t;

typedef enum {
    HEALTH_HEALTHY = 0,
    HEALTH_DEGRADED,
    HEALTH_WARNING,
    HEALTH_CRITICAL
} EngineHealth_t;

typedef enum {
    SENSOR_RPM = 0,
    SENSOR_COOLANT_TEMP,
    SENSOR_OIL_PRESSURE,
    SENSOR_BATTERY_VOLTAGE,
    SENSOR_LOAD_PCT,
    SENSOR_COUNT
} SensorChannelId_t;

typedef enum {
    SENSOR_OK = 0,
    SENSOR_DISCONNECTED,
    SENSOR_OUT_OF_RANGE,
    SENSOR_STUCK
} SensorHealth_t;

typedef enum {
    FAULT_SEV_INFO = 0,
    FAULT_SEV_WARNING,
    FAULT_SEV_CRITICAL
} FaultSeverity_t;

typedef enum {
    FAULT_COOLANT_OVERHEAT = 0,  /* FLT_001 */
    FAULT_LOW_OIL_PRESSURE,      /* FLT_002 */
    FAULT_LOW_BATTERY,           /* FLT_003 */
    FAULT_OVERSPEED,             /* FLT_004 */
    FAULT_SENSOR_DISCONNECT,     /* FLT_005 */
    FAULT_INVALID_SENSOR,        /* FLT_006 */
    FAULT_STUCK_SENSOR,          /* FLT_007 */
    FAULT_ABNORMAL_LOAD,         /* FLT_008 */
    FAULT_COUNT
} FaultId_t;

typedef struct {
    double value;
    bool present;
} RawSensorInput_t;

typedef struct {
    double min_val;
    double max_val;
} SensorBounds_t;

typedef struct {
    double coolant_temp_warn_c;
    double coolant_temp_crit_c;
    double coolant_temp_recover_c;

    double oil_pressure_warn_kpa;
    double oil_pressure_crit_kpa;
    double oil_pressure_recover_kpa;
    double oil_pressure_min_rpm;

    double battery_voltage_warn_v;
    double battery_voltage_crit_v;
    double battery_voltage_recover_v;

    double overspeed_warn_rpm;
    double overspeed_crit_rpm;
    double overspeed_recover_rpm;

    double abnormal_load_overload_pct;
    double abnormal_load_idle_max_pct;
    double abnormal_load_recover_pct;

    uint32_t debounce_detect_ticks;
    uint32_t debounce_recover_ticks;
    uint32_t disconnect_ticks;
    uint32_t stuck_ticks;
    double stuck_epsilon;
    double ema_alpha;

    SensorBounds_t bounds[SENSOR_COUNT];
} MonitorConfig_t;

typedef struct {
    double raw_value[SENSOR_COUNT];
    double filtered_value[SENSOR_COUNT];
    bool present[SENSOR_COUNT];
    bool has_valid_sample[SENSOR_COUNT];
    SensorHealth_t health[SENSOR_COUNT];
    uint32_t disconnect_streak[SENSOR_COUNT];
    uint32_t stuck_streak[SENSOR_COUNT];
    double prev_raw_value[SENSOR_COUNT];
    bool has_prev_raw[SENSOR_COUNT];
} SensorState_t;

typedef struct {
    FaultId_t id;
    const char *code;
    const char *description;
    const char *detection_condition;
    const char *recovery_condition;
    FaultSeverity_t severity;
    bool active;
    bool ever_triggered;
    uint32_t detect_streak;
    uint32_t recover_streak;
    uint32_t trigger_count;
} FaultEntry_t;

typedef struct {
    uint32_t tick;
    uint32_t dt_ms;
    bool clear_faults;
    RawSensorInput_t sensors[SENSOR_COUNT];
} SilInputFrame_t;

typedef struct {
    uint32_t tick;
    EngineState_t state;
    EngineHealth_t health;
    bool warning;
    bool shutdown_requested;
    double filtered[SENSOR_COUNT];
    SensorHealth_t sensor_health[SENSOR_COUNT];
    FaultEntry_t faults[FAULT_COUNT];
    uint32_t active_fault_count;
} MonitorOutput_t;

const char *engine_state_to_str(EngineState_t state);
const char *engine_health_to_str(EngineHealth_t health);
const char *sensor_channel_to_str(SensorChannelId_t ch);
const char *sensor_health_to_str(SensorHealth_t health);
const char *fault_severity_to_str(FaultSeverity_t sev);

#ifdef __cplusplus
}
#endif

#endif /* ENGINE_TYPES_H */
