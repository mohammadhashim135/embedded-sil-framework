#include "sil_protocol.h"

#include <ctype.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static const char *skip_ws(const char *p) {
    while (p && *p && isspace((unsigned char)*p)) {
        ++p;
    }
    return p;
}

/* Locate a JSON object value corresponding to a key inside [start, end). */
static const char *find_key_in_range(const char *start, const char *end, const char *key) {
    if (!start || !end || !key) return NULL;
    size_t key_len = strlen(key);
    const char *p = start;
    int depth = 0;
    bool in_str = false;

    while (p < end && *p) {
        if (*p == '"' && (p == start || *(p - 1) != '\\')) {
            if (!in_str) {
                /* Check key match when at current object depth 1 */
                if (depth == 1 && (size_t)(end - p) > key_len + 2) {
                    if (strncmp(p + 1, key, key_len) == 0 && p[1 + key_len] == '"') {
                        const char *after = skip_ws(p + 1 + key_len + 1);
                        if (after < end && *after == ':') {
                            return skip_ws(after + 1);
                        }
                    }
                }
            }
            in_str = !in_str;
        } else if (!in_str) {
            if (*p == '{' || *p == '[') {
                depth++;
            } else if (*p == '}' || *p == ']') {
                depth--;
                if (depth < 0) return NULL;
            }
        }
        ++p;
    }
    return NULL;
}

/* Given pointer at '{', find matching '}'. Returns NULL if unbalanced. */
static const char *find_matching_brace(const char *open_brace) {
    if (!open_brace || *open_brace != '{') return NULL;
    const char *p = open_brace;
    int depth = 0;
    bool in_str = false;

    while (*p) {
        if (*p == '"' && (p == open_brace || *(p - 1) != '\\')) {
            in_str = !in_str;
        } else if (!in_str) {
            if (*p == '{') {
                depth++;
            } else if (*p == '}') {
                depth--;
                if (depth == 0) {
                    return p;
                }
            }
        }
        ++p;
    }
    return NULL;
}

static bool parse_double_val(const char *val_ptr, double *out, bool *is_null) {
    if (!val_ptr || !out) return false;
    val_ptr = skip_ws(val_ptr);
    if (strncmp(val_ptr, "null", 4) == 0) {
        if (is_null) *is_null = true;
        *out = 0.0;
        return true;
    }
    if (is_null) *is_null = false;
    char *endptr = NULL;
    double parsed = strtod(val_ptr, &endptr);
    if (endptr == val_ptr || isnan(parsed) || isinf(parsed)) {
        return false;
    }
    *out = parsed;
    return true;
}

static bool parse_uint_val(const char *val_ptr, uint32_t *out) {
    if (!val_ptr || !out) return false;
    val_ptr = skip_ws(val_ptr);
    if (*val_ptr == '-') return false;
    char *endptr = NULL;
    unsigned long parsed = strtoul(val_ptr, &endptr, 10);
    if (endptr == val_ptr) {
        return false;
    }
    *out = (uint32_t)parsed;
    return true;
}

static bool parse_bool_val(const char *val_ptr, bool *out) {
    if (!val_ptr || !out) return false;
    val_ptr = skip_ws(val_ptr);
    if (strncmp(val_ptr, "true", 4) == 0) {
        *out = true;
        return true;
    }
    if (strncmp(val_ptr, "false", 5) == 0) {
        *out = false;
        return true;
    }
    return false;
}

bool sil_parse_input_line(const char *line, SilInputFrame_t *frame) {
    if (!line || !frame) return false;

    const char *root_start = skip_ws(line);
    if (*root_start != '{') return false;
    const char *root_end = find_matching_brace(root_start);
    if (!root_end) return false;
    root_end++; /* exclusive */

    memset(frame, 0, sizeof(*frame));
    frame->dt_ms = 500U;
    frame->clear_faults = false;

    const char *tick_ptr = find_key_in_range(root_start, root_end, "tick");
    if (!parse_uint_val(tick_ptr, &frame->tick)) {
        return false;
    }

    const char *dt_ptr = find_key_in_range(root_start, root_end, "dt_ms");
    if (dt_ptr) {
        if (!parse_uint_val(dt_ptr, &frame->dt_ms)) {
            return false;
        }
    }

    const char *clr_ptr = find_key_in_range(root_start, root_end, "clear_faults");
    if (clr_ptr) {
        if (!parse_bool_val(clr_ptr, &frame->clear_faults)) {
            return false;
        }
    }

    const char *sensors_obj = find_key_in_range(root_start, root_end, "sensors");
    if (!sensors_obj || *sensors_obj != '{') return false;
    const char *sensors_end = find_matching_brace(sensors_obj);
    if (!sensors_end) return false;
    sensors_end++;

    for (int i = 0; i < SENSOR_COUNT; ++i) {
        const char *ch_name = sensor_channel_to_str((SensorChannelId_t)i);
        const char *ch_obj = find_key_in_range(sensors_obj, sensors_end, ch_name);
        if (!ch_obj || *ch_obj != '{') return false;
        const char *ch_end = find_matching_brace(ch_obj);
        if (!ch_end) return false;
        ch_end++;

        const char *present_ptr = find_key_in_range(ch_obj, ch_end, "present");
        bool present = true;
        if (present_ptr && !parse_bool_val(present_ptr, &present)) {
            return false;
        }

        const char *val_ptr = find_key_in_range(ch_obj, ch_end, "value");
        if (!val_ptr) return false;

        double val = 0.0;
        bool is_null = false;
        if (!parse_double_val(val_ptr, &val, &is_null)) {
            return false;
        }
        if (present && is_null) {
            return false;
        }

        frame->sensors[i].present = present;
        frame->sensors[i].value = val;
    }

    return true;
}

static void maybe_load_double(const char *start, const char *end, const char *key, double *target) {
    const char *p = find_key_in_range(start, end, key);
    if (p) {
        double v = 0.0;
        bool is_null = false;
        if (parse_double_val(p, &v, &is_null) && !is_null) {
            *target = v;
        }
    }
}

static void maybe_load_uint(const char *start, const char *end, const char *key, uint32_t *target) {
    const char *p = find_key_in_range(start, end, key);
    if (p) {
        uint32_t v = 0U;
        if (parse_uint_val(p, &v)) {
            *target = v;
        }
    }
}

bool sil_load_config_file(const char *path, MonitorConfig_t *cfg) {
    if (!path || !cfg) return false;
    FILE *fp = fopen(path, "rb");
    if (!fp) return false;

    if (fseek(fp, 0, SEEK_END) != 0) {
        fclose(fp);
        return false;
    }
    long len = ftell(fp);
    if (len <= 0 || len > 1048576L) {
        fclose(fp);
        return false;
    }
    rewind(fp);

    char *buf = (char *)malloc((size_t)len + 1U);
    if (!buf) {
        fclose(fp);
        return false;
    }
    size_t read_bytes = fread(buf, 1, (size_t)len, fp);
    fclose(fp);
    buf[read_bytes] = '\0';

    const char *root_start = skip_ws(buf);
    const char *root_end = find_matching_brace(root_start);
    if (!root_start || !root_end) {
        free(buf);
        return false;
    }
    root_end++;

    const char *thr = find_key_in_range(root_start, root_end, "thresholds");
    if (thr && *thr == '{') {
        const char *thr_end = find_matching_brace(thr);
        if (thr_end) {
            thr_end++;
            maybe_load_double(thr, thr_end, "coolant_temp_warn_c", &cfg->coolant_temp_warn_c);
            maybe_load_double(thr, thr_end, "coolant_temp_crit_c", &cfg->coolant_temp_crit_c);
            maybe_load_double(thr, thr_end, "coolant_temp_recover_c", &cfg->coolant_temp_recover_c);
            maybe_load_double(thr, thr_end, "oil_pressure_warn_kpa", &cfg->oil_pressure_warn_kpa);
            maybe_load_double(thr, thr_end, "oil_pressure_crit_kpa", &cfg->oil_pressure_crit_kpa);
            maybe_load_double(thr, thr_end, "oil_pressure_recover_kpa", &cfg->oil_pressure_recover_kpa);
            maybe_load_double(thr, thr_end, "oil_pressure_min_rpm", &cfg->oil_pressure_min_rpm);
            maybe_load_double(thr, thr_end, "battery_voltage_warn_v", &cfg->battery_voltage_warn_v);
            maybe_load_double(thr, thr_end, "battery_voltage_crit_v", &cfg->battery_voltage_crit_v);
            maybe_load_double(thr, thr_end, "battery_voltage_recover_v", &cfg->battery_voltage_recover_v);
            maybe_load_double(thr, thr_end, "overspeed_warn_rpm", &cfg->overspeed_warn_rpm);
            maybe_load_double(thr, thr_end, "overspeed_crit_rpm", &cfg->overspeed_crit_rpm);
            maybe_load_double(thr, thr_end, "overspeed_recover_rpm", &cfg->overspeed_recover_rpm);
            maybe_load_double(thr, thr_end, "abnormal_load_overload_pct", &cfg->abnormal_load_overload_pct);
            maybe_load_double(thr, thr_end, "abnormal_load_idle_max_pct", &cfg->abnormal_load_idle_max_pct);
            maybe_load_double(thr, thr_end, "abnormal_load_recover_pct", &cfg->abnormal_load_recover_pct);
            maybe_load_uint(thr, thr_end, "debounce_detect_ticks", &cfg->debounce_detect_ticks);
            maybe_load_uint(thr, thr_end, "debounce_recover_ticks", &cfg->debounce_recover_ticks);
            maybe_load_uint(thr, thr_end, "disconnect_ticks", &cfg->disconnect_ticks);
            maybe_load_uint(thr, thr_end, "stuck_ticks", &cfg->stuck_ticks);
            maybe_load_double(thr, thr_end, "stuck_epsilon", &cfg->stuck_epsilon);
            maybe_load_double(thr, thr_end, "ema_alpha", &cfg->ema_alpha);
        }
    }

    const char *bounds = find_key_in_range(root_start, root_end, "sensor_bounds");
    if (bounds && *bounds == '{') {
        const char *bounds_end = find_matching_brace(bounds);
        if (bounds_end) {
            bounds_end++;
            for (int i = 0; i < SENSOR_COUNT; ++i) {
                const char *ch_name = sensor_channel_to_str((SensorChannelId_t)i);
                const char *ch_obj = find_key_in_range(bounds, bounds_end, ch_name);
                if (ch_obj && *ch_obj == '{') {
                    const char *ch_end = find_matching_brace(ch_obj);
                    if (ch_end) {
                        ch_end++;
                        maybe_load_double(ch_obj, ch_end, "min", &cfg->bounds[i].min_val);
                        maybe_load_double(ch_obj, ch_end, "max", &cfg->bounds[i].max_val);
                    }
                }
            }
        }
    }

    free(buf);
    return true;
}

int sil_format_output_line(const MonitorOutput_t *out, char *buf, size_t buf_size) {
    if (!out || !buf || buf_size < 128U) return -1;

    int offset = snprintf(
        buf,
        buf_size,
        "{\"tick\":%u,\"state\":\"%s\",\"health\":\"%s\","
        "\"warning\":%s,\"shutdown_requested\":%s,"
        "\"filtered\":{\"rpm\":%.3f,\"coolant_temp\":%.3f,\"oil_pressure\":%.3f,"
        "\"battery_voltage\":%.3f,\"load_pct\":%.3f},"
        "\"sensor_health\":{\"rpm\":\"%s\",\"coolant_temp\":\"%s\",\"oil_pressure\":\"%s\","
        "\"battery_voltage\":\"%s\",\"load_pct\":\"%s\"},"
        "\"active_faults\":[",
        out->tick,
        engine_state_to_str(out->state),
        engine_health_to_str(out->health),
        out->warning ? "true" : "false",
        out->shutdown_requested ? "true" : "false",
        out->filtered[SENSOR_RPM],
        out->filtered[SENSOR_COOLANT_TEMP],
        out->filtered[SENSOR_OIL_PRESSURE],
        out->filtered[SENSOR_BATTERY_VOLTAGE],
        out->filtered[SENSOR_LOAD_PCT],
        sensor_health_to_str(out->sensor_health[SENSOR_RPM]),
        sensor_health_to_str(out->sensor_health[SENSOR_COOLANT_TEMP]),
        sensor_health_to_str(out->sensor_health[SENSOR_OIL_PRESSURE]),
        sensor_health_to_str(out->sensor_health[SENSOR_BATTERY_VOLTAGE]),
        sensor_health_to_str(out->sensor_health[SENSOR_LOAD_PCT])
    );
    if (offset < 0 || (size_t)offset >= buf_size) return -1;

    bool first = true;
    for (int i = 0; i < FAULT_COUNT; ++i) {
        if (!out->faults[i].active) continue;
        int n = snprintf(
            buf + offset,
            buf_size - (size_t)offset,
            "%s{\"id\":\"%s\",\"description\":\"%s\",\"severity\":\"%s\","
            "\"active\":true,\"detection_condition\":\"%s\","
            "\"recovery_condition\":\"%s\",\"trigger_count\":%u}",
            first ? "" : ",",
            out->faults[i].code,
            out->faults[i].description,
            fault_severity_to_str(out->faults[i].severity),
            out->faults[i].detection_condition,
            out->faults[i].recovery_condition,
            out->faults[i].trigger_count
        );
        if (n < 0 || (size_t)(offset + n) >= buf_size) return -1;
        offset += n;
        first = false;
    }

    int tail = snprintf(
        buf + offset,
        buf_size - (size_t)offset,
        "],\"fault_count\":%u}",
        out->active_fault_count
    );
    if (tail < 0 || (size_t)(offset + tail) >= buf_size) return -1;
    return offset + tail;
}
