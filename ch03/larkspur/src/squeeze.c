#include "squeeze.h"

/* Stands in for a compression library: counts runs of equal bytes, up to MAX_RUN long. */
#define MAX_RUN 258

size_t squeeze_runs(const unsigned char *data, size_t n) {
    size_t runs = 0, i = 0;
    while (i < n) {
        size_t j = i + 1;
        while (j < n && data[j] == data[i] && j - i < MAX_RUN) j++;
        runs++;
        i = j;
    }
    return runs;
}
