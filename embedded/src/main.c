#include "engine_monitor.h"
#include "sil_protocol.h"

#include <stdio.h>
#include <string.h>

#define SIL_LINE_BUF_SIZE 8192

int main(int argc, char **argv) {
    const char *config_path = NULL;

    for (int i = 1; i < argc; ++i) {
        if (strcmp(argv[i], "--version") == 0) {
            printf("diesel_ecu 1.0.0\n");
            return 0;
        } else if (strcmp(argv[i], "--config") == 0 && (i + 1) < argc) {
            config_path = argv[++i];
        }
    }

    MonitorConfig_t cfg;
    engine_monitor_default_config(&cfg);
    if (config_path) {
        if (!sil_load_config_file(config_path, &cfg)) {
            fprintf(stderr, "Error: failed to load config file '%s'\n", config_path);
            return 2;
        }
    }

    EngineMonitor_t monitor;
    engine_monitor_init(&monitor, &cfg);

    char in_buf[SIL_LINE_BUF_SIZE];
    char out_buf[SIL_LINE_BUF_SIZE];

    while (fgets(in_buf, sizeof(in_buf), stdin) != NULL) {
        /* Skip empty whitespace-only lines */
        size_t len = strlen(in_buf);
        bool only_ws = true;
        for (size_t i = 0; i < len; ++i) {
            if (in_buf[i] != ' ' && in_buf[i] != '\t' &&
                in_buf[i] != '\r' && in_buf[i] != '\n') {
                only_ws = false;
                break;
            }
        }
        if (only_ws) {
            continue;
        }

        SilInputFrame_t input_frame;
        if (!sil_parse_input_line(in_buf, &input_frame)) {
            printf("{\"error\":\"malformed_input\"}\n");
            fflush(stdout);
            continue;
        }

        MonitorOutput_t output_frame;
        engine_monitor_step(&monitor, &input_frame, &output_frame);

        if (sil_format_output_line(&output_frame, out_buf, sizeof(out_buf)) < 0) {
            printf("{\"error\":\"output_buffer_overflow\"}\n");
        } else {
            printf("%s\n", out_buf);
        }
        fflush(stdout);
    }

    return 0;
}
