#ifndef SQUEEZE_H
#define SQUEEZE_H
#include <stddef.h>
#define SQUEEZE_WINDOW 32768
size_t squeeze_runs(const unsigned char *data, size_t n);
#endif
