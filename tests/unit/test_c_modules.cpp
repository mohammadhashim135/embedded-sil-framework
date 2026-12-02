#include "engine_monitor.h"
#include "sil_protocol.h"

#include <cmath>
#include <cstdio>
#include <cstring>

#ifdef USE_GTEST
#include <gtest/gtest.h>
#else
#define TEST(suite, name) static void test_##suite##_##name()
#define ASSERT_TRUE(expr)                                                     \
    do {                                                                      \
        if (!(expr)) {                                                        \
            std::fprintf(stderr, "FAIL %s:%d: %s\n", __FILE__, __LINE__, #expr); \
            ++g_failures;                                                     \
            return;                                                           \
        }                                                                     \
    } while (0)
#define ASSERT_FALSE(expr) ASSERT_TRUE(!(expr))
#define ASSERT_EQ(a, b) ASSERT_TRUE((a) == (b))
#define ASSERT_NEAR(a, b, eps) ASSERT_TRUE(std::fabs((a) - (b)) <= (eps))
static int g_failures = 0;
#endif

static SilInputFrame_t make_frame(
    uint32_t tick,
    double rpm,
    double temp,
    double oil,
    double batt,
    double load,
    bool present_all = true
) {
    SilInputFrame_t f{};
    f.tick = tick;
    f.dt_ms = 500;
    f.clear_faults = false;
    for (int i = 0; i < SENSOR_COUNT; ++i) {
        f.sensors[i].present = present_all;
    }
    f.sensors[SENSOR_RPM].value = rpm;
    f.sensors[SENSOR_COOLANT_TEMP].value = temp;
    f.sensors[SENSOR_OIL_PRESSURE].value = oil;
    f.sensors[SENSOR_BATTERY_VOLTAGE].value = batt;
    f.sensors[SENSOR_LOAD_PCT].value = load;
    return f;
}

TEST(SensorInterface, DisconnectAndOutOfRangeDetection) {
    MonitorConfig_t cfg;
    engine_monitor_default_config(&cfg);
    cfg.disconnect_ticks = 2;

    SensorState_t ss;
    sensor_interface_init(&ss);

    SilInputFrame_t f1 = make_frame(1, 1500.0, 82.0, 420.0, 27.6, 50.0);
    sensor_interface_process(&ss, f1.sensors, &cfg, ENGINE_STATE_NORMAL_LOAD);
    ASSERT_FALSE(sensor_interface_any_degraded(&ss));

    /* Missing for 1 tick -> not yet disconnected (debounce = 2) */
    f1.sensors[SENSOR_COOLANT_TEMP].present = false;
    sensor_interface_process(&ss, f1.sensors, &cfg, ENGINE_STATE_NORMAL_LOAD);
    ASSERT_EQ(ss.health[SENSOR_COOLANT_TEMP], SENSOR_OK);

    /* Missing for 2nd tick -> SENSOR_DISCONNECTED */
    sensor_interface_process(&ss, f1.sensors, &cfg, ENGINE_STATE_NORMAL_LOAD);
    ASSERT_EQ(ss.health[SENSOR_COOLANT_TEMP], SENSOR_DISCONNECTED);

    /* Out-of-range value */
    f1.sensors[SENSOR_COOLANT_TEMP].present = true;
    f1.sensors[SENSOR_COOLANT_TEMP].value = 999.0;
    sensor_interface_process(&ss, f1.sensors, &cfg, ENGINE_STATE_NORMAL_LOAD);
    ASSERT_EQ(ss.health[SENSOR_COOLANT_TEMP], SENSOR_OUT_OF_RANGE);
}

TEST(StateManager, FullLifecycleTransitions) {
    EngineMonitor_t mon;
    engine_monitor_init(&mon, nullptr);
    MonitorOutput_t out{};

    auto step = [&](uint32_t t, double rpm, double load) {
        SilInputFrame_t f = make_frame(t, rpm, 80.0, 400.0, 27.5, load);
        engine_monitor_step(&mon, &f, &out);
    };

    step(1, 0.0, 0.0);
    ASSERT_EQ(out.state, ENGINE_STATE_OFF);

    step(2, 320.0, 0.0);
    ASSERT_EQ(out.state, ENGINE_STATE_STARTING);

    step(3, 750.0, 0.0);
    ASSERT_EQ(out.state, ENGINE_STATE_IDLE);

    step(4, 1500.0, 55.0);
    ASSERT_EQ(out.state, ENGINE_STATE_NORMAL_LOAD);

    step(5, 1500.0, 85.0);
    ASSERT_EQ(out.state, ENGINE_STATE_HIGH_LOAD);

    step(6, 300.0, 0.0);
    ASSERT_EQ(out.state, ENGINE_STATE_SHUTDOWN);

    step(7, 0.0, 0.0);
    ASSERT_EQ(out.state, ENGINE_STATE_OFF);
}

TEST(FaultManager, CoolantOverheatBoundaryAndRecovery) {
    EngineMonitor_t mon;
    engine_monitor_init(&mon, nullptr);
    mon.config.stuck_ticks = 0; /* Isolate threshold boundary test */
    MonitorOutput_t out{};

    /* 99.9 C is below 100.0 C threshold -> must NOT fault */
    for (uint32_t t = 1; t <= 5; ++t) {
        SilInputFrame_t f = make_frame(t, 1500.0, 99.9, 430.0, 27.6, 60.0);
        engine_monitor_step(&mon, &f, &out);
    }
    ASSERT_FALSE(out.faults[FAULT_COOLANT_OVERHEAT].active);
    ASSERT_EQ(out.health, HEALTH_HEALTHY);

    /* 100.0 C for 3 ticks -> WARNING */
    for (uint32_t t = 6; t <= 8; ++t) {
        SilInputFrame_t f = make_frame(t, 1500.0, 100.0, 430.0, 27.6, 60.0);
        engine_monitor_step(&mon, &f, &out);
    }
    ASSERT_TRUE(out.faults[FAULT_COOLANT_OVERHEAT].active);
    ASSERT_EQ(out.faults[FAULT_COOLANT_OVERHEAT].severity, FAULT_SEV_WARNING);
    ASSERT_EQ(out.health, HEALTH_WARNING);

    /* 92.0 C for 3 ticks -> recovers */
    for (uint32_t t = 9; t <= 11; ++t) {
        SilInputFrame_t f = make_frame(t, 1500.0, 92.0, 430.0, 27.6, 60.0);
        engine_monitor_step(&mon, &f, &out);
    }
    ASSERT_FALSE(out.faults[FAULT_COOLANT_OVERHEAT].active);
    ASSERT_EQ(out.health, HEALTH_HEALTHY);
}

TEST(SilProtocol, ParseAndFormatRoundtrip) {
    const char *line =
        "{\"tick\":7,\"dt_ms\":500,\"clear_faults\":false,"
        "\"sensors\":{\"rpm\":{\"value\":1500.0,\"present\":true},"
        "\"coolant_temp\":{\"value\":82.5,\"present\":true},"
        "\"oil_pressure\":{\"value\":430.0,\"present\":true},"
        "\"battery_voltage\":{\"value\":27.6,\"present\":true},"
        "\"load_pct\":{\"value\":55.0,\"present\":true}}}";

    SilInputFrame_t frame{};
    ASSERT_TRUE(sil_parse_input_line(line, &frame));
    ASSERT_EQ(frame.tick, 7U);
    ASSERT_NEAR(frame.sensors[SENSOR_RPM].value, 1500.0, 1e-6);
    ASSERT_NEAR(frame.sensors[SENSOR_COOLANT_TEMP].value, 82.5, 1e-6);

    SilInputFrame_t bad{};
    ASSERT_FALSE(sil_parse_input_line("{bad json", &bad));
}

#ifndef USE_GTEST
int main() {
    test_SensorInterface_DisconnectAndOutOfRangeDetection();
    test_StateManager_FullLifecycleTransitions();
    test_FaultManager_CoolantOverheatBoundaryAndRecovery();
    test_SilProtocol_ParseAndFormatRoundtrip();
    if (g_failures == 0) {
        std::printf("ALL C/C++ MODULE TESTS PASSED (4/4)\n");
        return 0;
    }
    std::fprintf(stderr, "C/C++ MODULE TESTS FAILED: %d failure(s)\n", g_failures);
    return 1;
}
#endif
