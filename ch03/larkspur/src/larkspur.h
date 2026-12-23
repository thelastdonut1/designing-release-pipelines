#ifndef LARKSPUR_H
#define LARKSPUR_H
#include <stddef.h>
#include <stdio.h>

struct command { const char *name; int (*run)(int argc, char **argv); };
extern const struct command commands[];
extern const size_t command_count;

int cmd_pack(int, char **);
int cmd_unpack(int, char **);
int cmd_list(int, char **);
int cmd_check(int, char **);
int cmd_repair(int, char **);
int cmd_watch(int, char **);

#define FAIL(msg) (fprintf(stderr, "%s:%d: %s\n", __FILE__, __LINE__, (msg)), 1)
#endif
