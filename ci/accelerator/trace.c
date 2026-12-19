/* Optional CUPTI activity collector linked into a separate, owned test program.
   Output only GPU grid dimensions and relative device timestamps. */
#include <cupti.h>
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static void CUPTIAPI allocate_records(uint8_t **buf, size_t *size, size_t *max) {
    *size = 2 * 1024 * 1024;
    *buf = malloc(*size);
    if (!*buf) abort();
    *max = 0;
}

static void CUPTIAPI report_records(CUcontext context, uint32_t stream,
                                   uint8_t *buf, size_t size, size_t valid) {
    CUpti_Activity *record = NULL;
    (void)size;
    while (cuptiActivityGetNextRecord(buf, valid, &record) == CUPTI_SUCCESS) {
        if (record->kind != CUPTI_ACTIVITY_KIND_CONCURRENT_KERNEL) continue;
        const CUpti_ActivityKernel9 *kernel = (const CUpti_ActivityKernel9 *)record;
        if (kernel->name && strcmp(kernel->name, "fplus") == 0)
            printf("GPU_ACTIVITY %d %d %" PRIu64 " %" PRIu64 "\n",
                   kernel->gridX, kernel->blockX, kernel->start, kernel->end);
    }
    size_t dropped = 0;
    if (cuptiActivityGetNumDroppedRecords(context, stream, &dropped) == CUPTI_SUCCESS && dropped)
        printf("GPU_DROPPED %zu\n", dropped);
    free(buf);
}

void fpp_trace_begin(void) {
    if (cuptiActivityRegisterCallbacks(allocate_records, report_records) != CUPTI_SUCCESS ||
        cuptiActivityEnable(CUPTI_ACTIVITY_KIND_CONCURRENT_KERNEL) != CUPTI_SUCCESS)
        exit(91);
}

void fpp_trace_end(void) {
    if (cuptiActivityFlushAll(CUPTI_ACTIVITY_FLAG_FLUSH_FORCED) != CUPTI_SUCCESS)
        exit(92);
}
