#include "larkspur.h"
#include "squeeze.h"

static unsigned char room[SQUEEZE_WINDOW];

int cmd_pack(int argc, char **argv) {
    if (argc < 2) return FAIL("pack needs a file");
    FILE *f = fopen(argv[1], "rb");
    if (!f) return FAIL("cannot open the file");
    size_t n, total = 0, runs = 0;
    while ((n = fread(room, 1, sizeof room, f)) > 0) {
        total += n;
        runs += squeeze_runs(room, n);
    }
    fclose(f);
    printf("%s: %zu bytes, %zu runs\n", argv[1], total, runs);
    return 0;
}
int cmd_unpack(int argc, char **argv) { (void)argv; return argc < 2 ? FAIL("unpack needs a file") : 0; }
int cmd_list(int argc, char **argv) { (void)argv; return argc < 2 ? FAIL("list needs a file") : 0; }
int cmd_check(int argc, char **argv) { (void)argv; return argc < 2 ? FAIL("check needs a file") : 0; }
int cmd_repair(int argc, char **argv) { (void)argv; return argc < 2 ? FAIL("repair needs a file") : 0; }
int cmd_watch(int argc, char **argv) { (void)argv; return argc < 2 ? FAIL("watch needs a folder") : 0; }
