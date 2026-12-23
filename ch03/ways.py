"""What a small program asks of the customer's C library, built in the ordinary way and in two others.

Linux with gcc, binutils and Go. "links the C library in" is -static; "does without it" is Go with CGO_ENABLED=0.
"""
import os, re, subprocess, tempfile
from pathlib import Path
import needs

EMPTY = "int main(void) { return 0; }\n"
LOOKUP = '#include <netdb.h>\nint main(void) { struct addrinfo *a = 0; return getaddrinfo("localhost", 0, 0, &a); }\n'
GO = 'package main\n\nimport (\n\t"fmt"\n\t"net"\n)\n\nfunc main() { fmt.Println(net.LookupHost("localhost")) }\n'


def run(cwd: Path, *cmd, **env) -> str:
    return subprocess.run(cmd, cwd=cwd, env=dict(os.environ, **env), check=True, capture_output=True, text=True).stderr


def report(label: str, program: Path) -> None:
    asked = {needs.number(v) for v in needs.versions(str(program)).values()}
    wants = "glibc " + ".".join(map(str, max(asked))) if asked else "no glibc"
    print(f"{label:<34}{program.stat().st_size:>9,} bytes   asks for {wants}")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as t:
        d = Path(t)
        (d / "go").mkdir()
        for name, text in (("empty.c", EMPTY), ("lookup.c", LOOKUP), ("go/main.go", GO),
                           ("go/go.mod", "module example.com/larkspur\n\ngo 1.21\n")):
            (d / name).write_text(text)
        run(d, "gcc", "empty.c", "-o", "a"); report("empty C program", d / "a")
        run(d, "gcc", "-static", "empty.c", "-o", "b"); report("  links the C library in", d / "b")
        for c in "10":
            run(d / "go", "go", "build", "-trimpath", "-o", f"out{c}", ".", CGO_ENABLED=c)
        report("Go program that looks up a name", d / "go" / "out1")
        report("  does without the C library", d / "go" / "out0")
        said = run(d, "gcc", "-static", "lookup.c", "-o", "c")
        print("\n" + re.search(r"warning: .*", said).group())
