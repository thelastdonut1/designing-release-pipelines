"""A forgotten dependency passes every test at home.

Larkspur's `check` command calls tally, a small checksum library. The build command links it, but nobody
put it on the list of things Larkspur needs. A machine is a folder of installed libraries here, and
the compiler and the loader look in that folder as well as in the standard places.
Linux with gcc and binutils.
"""
import os, re, shutil, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE / "larkspur")]
import build as larkspur, needs                                            # noqa: E402

HEADER = "unsigned tally(const unsigned char *data, unsigned long n);\n"
LIBRARY = ('#include "tally.h"\nunsigned tally(const unsigned char *data, unsigned long n) {\n'
           "    unsigned sum = 0;\n    while (n--) sum = sum * 31 + *data++;\n    return sum;\n}\n")
CHECK = '''int cmd_check(int argc, char **argv) {
    if (argc < 2) return FAIL("check needs a file");
    FILE *f = fopen(argv[1], "rb");
    if (!f) return FAIL("cannot open the file");
    size_t n = fread(room, 1, sizeof room, f);
    fclose(f);
    printf("%s: %08x\\n", argv[1], tally(room, n));
    return 0;
}'''


def machine(home: Path, name: str, has_tally: bool) -> dict:
    """The environment of a machine: where its compiler and its loader find installed libraries."""
    root = home / name
    (root / "include").mkdir(parents=True)
    (root / "lib").mkdir()
    if has_tally:
        (root / "include" / "tally.h").write_text(HEADER)
        (root / "tally.c").write_text(LIBRARY)
        subprocess.run(["gcc", "-O2", "-shared", "-fPIC", f"-I{root}/include", "-Wl,-soname,libtally.so.1",
                        "-o", root / "lib" / "libtally.so.1", root / "tally.c"], check=True)
        (root / "lib" / "libtally.so").symlink_to("libtally.so.1")
    return dict(os.environ, CPATH=f"{root}/include", LIBRARY_PATH=f"{root}/lib", LD_LIBRARY_PATH=f"{root}/lib")


def source(home: Path) -> Path:
    root = home / "source"
    shutil.copytree(HERE / "larkspur", root, ignore=shutil.ignore_patterns("__pycache__", "larkspur"))
    larkspur.command_table(root, larkspur.ALL_FIXES)
    f = root / "src" / "actions.c"
    text, n = re.subn(r"^int cmd_check.*$", lambda m: CHECK, f.read_text(), flags=re.M)
    assert n == 1
    f.write_text("#include <tally.h>\n" + text)
    return root


def last(text: str) -> str:
    """The part of an error message that names the missing thing."""
    return re.search(r"(fatal error: .*|\S+\.so\S*: cannot open.*)", text).group(1)


def compile_on(env: dict, root: Path, out: Path) -> str:
    r = subprocess.run(["gcc", "-O2", '-DBUILT_BY="release"', "-o", out, *sorted((root / "src").glob("*.c")),
                        "-ltally"], env=env, capture_output=True, text=True)
    return last(r.stderr) if r.returncode else ""


def start(env: dict, program: Path) -> str:
    """The whole test suite: does `larkspur check` answer with a checksum?"""
    r = subprocess.run([program, "check", HERE / "larkspur" / "commands.txt"], env=env, capture_output=True, text=True)
    return last(r.stderr) if r.returncode else "tests pass" if re.search(r": [0-9a-f]{8}$", r.stdout) else "tests fail"


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as t:
        home = Path(t)
        root = source(home)
        for name in ("Ana's laptop", "build machine"):
            env = machine(home, name, has_tally=True)
            program = home / name / "larkspur"
            print(f"{name:<16} {compile_on(env, root, program) or 'builds, ' + start(env, program)}")
        print(f"{'a customer':<16} {start(machine(home, 'customer', has_tally=False), program)}")
        print(f"{'only the list':<16} {compile_on(machine(home, 'list', has_tally=False), root, home / 'never')}")
        print("\n" + "\n".join(f"larkspur: {p}" for p in needs.problems(str(program))))
