/* A made-up picture viewer that crashes when a file claims too many colours. */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <ucontext.h>
#include <unistd.h>

static void report(int sig, siginfo_t *info, void *context) {
    ucontext_t *c = context;
    char *pc = (char *)c->uc_mcontext.gregs[REG_RIP];
    Dl_info module;
    dladdr(pc, &module);
    char text[32];                                    /* no printf: the heap is broken */
    int n = snprintf(text, sizeof text, "%lx\n", (long)(pc - (char *)module.dli_fbase));
    _exit(write(1, text, n) == n ? 3 : 4);
}

#ifdef V2_4                       /* 2.4.0 added this function above the others */
__attribute__((noinline)) int check_size(int width, int height) {
    if (width <= 0 || height <= 0) return 0;
    if (width > 1 << 14 || height > 1 << 14) return 0;
    if ((long)width * height > 1 << 26) return 0;
    return width / height < 64 && height / width < 64;
}
#endif

__attribute__((noinline)) int read_header(const unsigned char *file) {
    int width = file[0] << 8 | file[1];
    int height = file[2] << 8 | file[3];
    return width * height;
}

__attribute__((noinline)) void read_palette(int *palette, const unsigned char *file, int n) {
    for (int i = 0; i < n; i++)
        palette[i] = file[i % 16] * 0x10101;
}

__attribute__((noinline)) int draw_row(const int *palette, const unsigned char *row, int n) {
    int sum = 0;
    for (int i = 0; i < n; i++)
        sum += palette[row[i % 16]];
    return sum;
}

int main(int argc, char **argv) {
    struct sigaction act = {.sa_sigaction = report, .sa_flags = SA_SIGINFO};
    sigaction(SIGSEGV, &act, 0);
    unsigned char file[16] = {0, 64, 0, 48};
    int colours = argc > 1 ? atoi(argv[1]) : 16;
    int *palette = malloc(256 * sizeof *palette);
#ifdef V2_4
    if (!check_size(64, 48)) return 1;
#endif
    int pixels = read_header(file);
    read_palette(palette, file, colours);                     /* no upper limit */
    return (pixels + draw_row(palette, file, 16)) & 0;
}
