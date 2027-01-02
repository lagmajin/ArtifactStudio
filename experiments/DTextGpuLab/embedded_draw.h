#pragma once
#include <stddef.h>
#include <stdint.h>

// Single-threaded Windows x64 worker. Trusted 18-vertex layout, six local
// indices, transform, four RGBA8 atlases, VS and PS. Inputs borrowed during open.
struct DGBlob { const void* data; size_t bytes; };
struct DGCommand {
    uint32_t indexed, count, instances, first;
    int32_t base;
    uint32_t firstInstance;
};
#ifdef __cplusplus
extern "C" {
#endif
int dg_open(const struct DGBlob* inputs, uint32_t count);
int dg_draw(const struct DGCommand* commands, uint32_t count, void* rgba, size_t capacity);
int dg_close(void);
#ifdef __cplusplus
}
#endif
