"""Turn an address from a crash report into a line of source, with the right symbols and the wrong ones.

Needs Linux on x86-64, gcc and binutils.
"""
import re, subprocess, tempfile
from pathlib import Path

HERE, OUT = Path(__file__).resolve().parent, Path(tempfile.mkdtemp())


def run(*args, **kw):
    return subprocess.run(args, capture_output=True, text=True, **kw).stdout


def build(version, *flags):
    exe, symbols = OUT / f"larkspur-{version}", OUT / f"larkspur-{version}.debug"
    run("gcc", "-O1", "-g", f"-ffile-prefix-map={HERE}=.", "-Wl,--build-id", *flags,
        "viewer.c", "-o", str(exe), "-ldl", cwd=HERE)              # no local paths in the output
    run("objcopy", "--only-keep-debug", str(exe), str(symbols))    # we keep this
    run("strip", str(exe))                                         # the customer gets this
    return exe, symbols


def build_id(file):
    return re.search(r"Build ID: (\w+)", run("readelf", "-n", str(file)))[1]


exe, right = build("2.2.0")
_, wrong = build("2.4.0", "-DV2_4")
offset = run(str(exe), "90000000").strip()
print(f"from the field:  larkspur, build {build_id(exe)[:12]}, crashed at {offset}\n")
for name, symbols in ("2.2.0", right), ("2.4.0", wrong):
    function, line = run("addr2line", "-f", "-s", "-e", str(symbols), "0x" + offset).splitlines()
    print(f"symbols of {name}  build {build_id(symbols)[:12]}  {function:13} {line.split()[0]}")
