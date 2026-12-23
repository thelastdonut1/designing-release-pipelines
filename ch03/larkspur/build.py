"""Builds Larkspur, a small C program made up for this book.

Every leak in here is an ordinary habit, not a trick. Each entry in `fixes` turns one off:
  order  sort the generated table instead of walking a set
  time   tell the compiler which time to use (SOURCE_DATE_EPOCH)
  user   stop writing the builder's name into the program
  path   cut the folder's name out of everything the compiler writes (-ffile-prefix-map)
"""
import getpass, os, subprocess
from pathlib import Path

SOURCE_TIME = "1700000000"        # used when nobody passes the commit's own time in SOURCE_DATE_EPOCH
ALL_FIXES = ("order", "time", "user", "path")


def command_table(root: Path, fixes) -> Path:
    names = set((root / "commands.txt").read_text().split())       # a set, to drop duplicates
    names = sorted(names) if "order" in fixes else names
    rows = "".join(f'    {{"{n}", cmd_{n}}},\n' for n in names)
    out = root / "src" / "commands.c"
    out.write_text('#include "larkspur.h"\nconst struct command commands[] = {\n' + rows +
                   "};\nconst size_t command_count = sizeof commands / sizeof *commands;\n")
    return out


def build(root: Path, fixes=(), cc="gcc", flags=("-O2", "-g")) -> Path:
    root = root.resolve()
    command_table(root, fixes)
    who = "release" if "user" in fixes else getpass.getuser()
    args = [cc, *flags, f'-DBUILT_BY="{who}"']
    env = dict(os.environ)
    source_time = env.pop("SOURCE_DATE_EPOCH", SOURCE_TIME)
    if "time" in fixes:
        env["SOURCE_DATE_EPOCH"] = source_time
    if "path" in fixes:
        args.append(f"-ffile-prefix-map={root}=.")
    sources = sorted(str(p) for p in (root / "src").glob("*.c"))
    out = root / "larkspur"
    subprocess.run([*args, "-o", str(out), *sources], check=True, env=env, cwd=root)
    return out


if __name__ == "__main__":
    print(build(Path(__file__).parent))
