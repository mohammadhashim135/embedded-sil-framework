#ifndef SIL_PROTOCOL_H
#define SIL_PROTOCOL_H

#include <stddef.h>
#include "engine_types.h"

#ifdef __cplusplus
extern "C" {
#endif

/* Load threshold overrides from JSON file; returns true on success, false on file/parse error. */
bool sil_load_config_file(const char *path, MonitorConfig_t *cfg);

/* Parse one NDJSON input frame line into SilInputFrame_t. Returns true if valid. */
bool sil_parse_input_line(const char *line, SilInputFrame_t *frame);

/* Serialize MonitorOutput_t into a single-line NDJSON string. Returns bytes written or -1 on overflow. */
int sil_format_output_line(const MonitorOutput_t *out, char *buf, size_t buf_size);

#ifdef __cplusplus
}
#endif

#endif /* SIL_PROTOCOL_H */
