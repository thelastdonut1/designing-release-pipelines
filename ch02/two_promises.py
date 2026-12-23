"""Callers still compile, or callers still run? One small change to a C library keeps only the first promise.

    python two_promises.py         needs a C compiler called cc (on Windows, the one from MinGW)

Library 2.5.0 adds a paper size and puts it where the alphabet wants it. No function changes and nothing is
removed, so a program that uses the library compiles as before. A program compiled earlier holds the old number.
"""
import os, subprocess, sys, tempfile
from pathlib import Path

HEADER = {"2.4.0": "enum paper { A4, LETTER };", "2.5.0": "enum paper { A4, A5, LETTER };"}
NAMES = {"2.4.0": '"A4", "LETTER"', "2.5.0": '"A4", "A5", "LETTER"'}
LIBRARY = '#include "paper.h"\nconst char *paper_name(enum paper p) {{ return (const char *[]){{ {} }}[p]; }}\n'
FILE = {"win32": "libpaper.dll", "darwin": "libpaper.dylib"}.get(sys.platform, "libpaper.so")
PROGRAM = """#include <stdio.h>
#include "paper.h"
int main(void) { printf("asks for LETTER, gets %s\\n", paper_name(LETTER)); }
"""


def run(where: Path, *command: str) -> str:
    env = os.environ | {"LD_LIBRARY_PATH": str(where), "DYLD_LIBRARY_PATH": str(where)}
    return subprocess.run(command, cwd=where, env=env, capture_output=True, text=True, check=True).stdout.strip()


def install(where: Path, version: str) -> None:
    """Replace the library and its header, as an update on a customer's machine would."""
    (where / "paper.h").write_text(HEADER[version] + "\nconst char *paper_name(enum paper p);\n")
    (where / "paper.c").write_text(LIBRARY.format(NAMES[version]))
    run(where, "cc", "-Wall", "-Werror", "-shared", "-fPIC", "-o", FILE, "paper.c")


def compile_program(where: Path) -> None:
    (where / "main.c").write_text(PROGRAM)
    run(where, "cc", "-Wall", "-Werror", "-o", "program", "main.c", "-L.", "-lpaper")


with tempfile.TemporaryDirectory() as folder:
    here = Path(folder)
    install(here, "2.4.0")
    compile_program(here)
    print("compiled with 2.4.0, running with 2.4.0  ", run(here, str(here / "program")))
    install(here, "2.5.0")
    print("the same program, running with 2.5.0     ", run(here, str(here / "program")))
    compile_program(here)
    print("compiled again, running with 2.5.0       ", run(here, str(here / "program")))
