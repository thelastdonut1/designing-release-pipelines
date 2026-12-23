#include "larkspur.h"
#include <string.h>

int main(int argc, char **argv) {
    if (argc > 1 && strcmp(argv[1], "--version") == 0) {
        printf("larkspur 2.4.1, built %s %s by %s\n", __DATE__, __TIME__, BUILT_BY);
        return 0;
    }
    for (size_t i = 0; argc > 1 && i < command_count; i++)
        if (strcmp(argv[1], commands[i].name) == 0)
            return commands[i].run(argc - 1, argv + 1);
    return FAIL("unknown command");
}
