"""What does this Linux program ask of the machine it runs on?

    python3 needs.py PROGRAM [--list LIBRARY ...] [--oldest VERSION]

Compares the shared libraries that the program asks for with your list, and the version of the C library
with the oldest one you support. Exit code 1 means that it asks for something you didn't expect.
Needs objdump (binutils). It can't see a library that the program opens by name while it runs.
"""
import argparse, re, subprocess, sys

ALWAYS_THERE = {"libc.so.6", "libm.so.6", "ld-linux-x86-64.so.2"}


def objdump(flag: str, program: str) -> str:
    r = subprocess.run(["objdump", flag, program], capture_output=True, text=True)
    if r.returncode and "not a dynamic object" not in r.stderr:
        sys.exit(r.stderr.strip())
    return r.stdout                              # a program that brings everything along asks for nothing


def versions(program: str) -> dict[str, str]:
    table = objdump("-T", program)
    return {name: version for version, name in re.findall(r"\(?GLIBC_([\d.]+)\)?\s+(\S+)$", table, re.M)}


def libraries(program: str) -> list[str]:
    return re.findall(r"NEEDED\s+(\S+)", objdump("-p", program))


def number(version: str) -> tuple[int, ...]:
    return tuple(int(n) for n in version.split("."))


def problems(program: str, listed=(), oldest: str = "") -> list[str]:
    found = [f"asks for {name}, which is not on the list"
             for name in libraries(program) if name not in ALWAYS_THERE | set(listed)]
    if oldest:
        found += [f"{name} needs glibc {version}, we support {oldest}"
                  for name, version in sorted(versions(program).items()) if number(version) > number(oldest)]
    return found


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("program")
    ap.add_argument("--list", nargs="*", default=[], metavar="LIBRARY")
    ap.add_argument("--oldest", default="", metavar="VERSION")
    o = ap.parse_args()
    found = problems(o.program, o.list, o.oldest)
    for p in found:
        print(f"{o.program}: {p}")
    sys.exit(bool(found))
