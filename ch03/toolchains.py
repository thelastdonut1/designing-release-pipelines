"""The same tiny program, built twice in two folders a few seconds apart, by whatever is installed here.

For each tool: do the two outputs match with its ordinary settings, and with one setting changed? The linkers of Windows
and macOS write more into a program than the one on Linux, so there some tools need another setting or a second one.
"""
import hashlib, importlib.util, os, re, shutil, subprocess, sys, tempfile, time
from pathlib import Path

SOURCE_TIME = "1700000000"
C = '#include <assert.h>\nint main(int n, char **v) { (void)v; assert(n < 9); return 0; }\n'
GO = 'package main\n\nimport "fmt"\n\nfunc main() { fmt.Println("larkspur") }\n'
RUST = 'fn main() { assert!(std::env::args().count() < 9); println!("larkspur"); }\n'
RUST_LIB = ('use bytes::{Buf, BytesMut};\nfn main() { let mut b = BytesMut::from(&b"larkspur"[..]);\n'
            'b.advance(std::env::args().count() * 5); println!("{}", b.len()); }\n')
JAVA = 'public class Larkspur { public static void main(String[] a) { System.out.println("larkspur"); } }\n'
PYPROJECT = ('[build-system]\nrequires = ["setuptools"]\nbuild-backend = "setuptools.build_meta"\n'
             '[project]\nname = "larkspur"\nversion = "2.4.1"\n')
FILES = {
    "main.c": C, "go/main.go": GO, "go/go.mod": "module example.com/larkspur\n\ngo 1.21\n",
    "src/main.rs": RUST, "Cargo.toml": '[package]\nname = "larkspur"\nversion = "2.4.1"\nedition = "2021"\n',
    "lib/src/main.rs": RUST_LIB, "lib/Cargo.toml": '[package]\nname = "larkspur"\nversion = "2.4.1"\n'
                                                   'edition = "2021"\n[dependencies]\nbytes = "=1.7.1"\n',
    "Larkspur.java": JAVA, "package.json": '{"name": "larkspur", "version": "2.4.1"}\n', "index.js": "1;\n",
    "pyproject.toml": PYPROJECT, "larkspur/__init__.py": "\n",
    "packed/larkspur.py": "import json, zipfile\nprint('larkspur')\n",
}


def run(cwd: Path, *cmd, **env):
    exe = shutil.which(cmd[0])
    r = subprocess.run([exe, *map(str, cmd[1:])], cwd=cwd, env=dict(os.environ, **env), capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(f"{' '.join(map(str, cmd))}\n{r.stderr[-800:]}")


def wheel(d, **env):
    shutil.rmtree(d / "out", ignore_errors=True)
    run(d, sys.executable, "-m", "pip", "wheel", "--quiet", "--no-deps", "--wheel-dir", "out", ".", **env)
    return next((d / "out").glob("*.whl"))


def jar(d, *extra):
    run(d, "javac", "Larkspur.java")
    run(d, "jar", "--create", "--file", "l.jar", *extra, "Larkspur.class")
    return d / "l.jar"


def cc(name, *flags):
    return lambda d: (run(d, name, "-O2", *[f.format(d=d) for f in flags], "main.c", "-o", "c.out"), d / "c.out")[1]


def go(*flags):
    return lambda d: (run(d / "go", "go", "build", *flags, "-o", "go.out", "."), d / "go" / "go.out")[1]


def npm(d):
    run(d, "npm", "pack", "--silent")
    return d / "larkspur-2.4.1.tgz"


def cargo(d, **env):
    run(d, "cargo", "build", "--release", "--quiet", **env)
    return d / "target" / "release" / ("larkspur.exe" if os.name == "nt" else "larkspur")


def cargo_lib(d, remap=False, more=""):
    """One library from crates.io. Each person has their own Cargo folder, as people do. Needs the network."""
    home = d / "cargo-home"
    run(d / "lib", "cargo", "fetch", "--quiet", CARGO_HOME=str(home))
    flags = " ".join(f"--remap-path-prefix={r}{os.sep}=registry/" for r in (home / "registry" / "src").iterdir())
    return cargo(d / "lib", CARGO_HOME=str(home), RUSTFLAGS=flags + more if remap else "")


def pyinstaller(d, kind, **env):
    """The program with Python around it. For --onedir the answer covers every file in the folder."""
    run(d / "packed", sys.executable, "-m", "PyInstaller", kind, "--clean", "--noconfirm", "--log-level", "ERROR", "larkspur.py", **env)
    made = [p for p in sorted((d / "packed" / "dist").rglob("*"), key=Path.as_posix) if p.is_file()]
    every = d / "every_file.txt"
    every.write_text("".join(f"{p.name} {hashlib.sha256(p.read_bytes()).hexdigest()}\n" for p in made))
    return every


FIXED = {"SOURCE_DATE_EPOCH": SOURCE_TIME, "PYTHONHASHSEED": "1"}
CASES = [
    ("gcc", "gcc -O2", cc("gcc"), None, None),
    ("gcc", "gcc -O2 -g", cc("gcc", "-g"), "-ffile-prefix-map", cc("gcc", "-g", "-ffile-prefix-map={d}=.")),
    ("clang", "clang -O2 -g", cc("clang", "-g"), "-ffile-prefix-map", cc("clang", "-g", "-ffile-prefix-map={d}=.")),
    ("go", "go build", go(), "-trimpath", go("-trimpath")),
    ("cargo", "cargo build --release", cargo, None, None),
    ("cargo", "  ... plus one library", cargo_lib, "--remap-path-prefix", lambda d: cargo_lib(d, remap=True)),
    ("jar", "jar --create", jar, "--date", lambda d: jar(d, "--date=2023-11-14T22:13:20Z")),
    ("pip", "pip wheel (setuptools)", wheel, "SOURCE_DATE_EPOCH", lambda d: wheel(d, SOURCE_DATE_EPOCH=SOURCE_TIME)),
    ("npm", "npm pack", npm, None, None),
    ("PyInstaller", "pyinstaller, one folder", lambda d: pyinstaller(d, "--onedir"), "two variables", lambda d: pyinstaller(d, "--onedir", **FIXED)),
    ("PyInstaller", "pyinstaller, one file", lambda d: pyinstaller(d, "--onefile"), "two variables", lambda d: pyinstaller(d, "--onefile", **FIXED)),
]


def mac(name):
    """There the program holds the names and times of its object files, and in a single command those names are random."""
    def build(d):
        run(d, name, "-O2", "-g", f"-ffile-prefix-map={d}=.", "-c", "main.c", "-o", "main.o")
        run(d, name, "main.o", "-o", "c.out", f"-Wl,-oso_prefix,{d}/", "-Wl,-reproducible")
        return d / "c.out"
    return build


MAP, NO_TIME, BREPRO = "-ffile-prefix-map={d}=.", "-Wl,--no-insert-timestamp", "-Clink-arg=/Brepro"
ELSEWHERE = {"win32": {                       # a Windows program has the time in its header, unless the linker is told
    "gcc -O2": ("--no-insert-timestamp", cc("gcc", NO_TIME)),
    "gcc -O2 -g": ("that and -ffile-prefix-map", cc("gcc", "-g", MAP, NO_TIME)),
    "clang -O2 -g": ("the map, /Brepro and /pdbaltpath", cc("clang", "-g", MAP, "-Wl,/Brepro", "-Wl,/pdbaltpath:c.pdb")),
    "cargo build --release": ("/Brepro", lambda d: cargo(d, RUSTFLAGS=BREPRO)),
    "  ... plus one library": ("--remap-path-prefix and /Brepro", lambda d: cargo_lib(d, True, " " + BREPRO)),
}, "darwin": {name + " -O2 -g": ("the map, -oso_prefix and -reproducible", mac(name)) for name in ("gcc", "clang")}}


def twice(home: Path, build) -> bool:
    seen = []
    for who in ("ana", "ben"):
        d = home / who
        shutil.rmtree(d, ignore_errors=True)
        for name, text in FILES.items():
            (d / name).parent.mkdir(parents=True, exist_ok=True)
            (d / name).write_text(text)
        seen.append(hashlib.sha256(Path(build(d)).read_bytes()).hexdigest())
        time.sleep(2.1)                       # zip files count in steps of two seconds
    return seen[0] == seen[1]


if __name__ == "__main__":
    word = {True: "same", False: "different"}
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
        home = Path(t).resolve()              # on a Mac the temporary folder is reached through a link
        for exe, label, plain, setting, fixed in CASES:
            setting, fixed = ELSEWHERE.get(sys.platform, {}).get(label, (setting, fixed))
            if not (importlib.util.find_spec(exe) if exe == "PyInstaller" else shutil.which(exe)):
                print(f"{label:<26}not installed here")
                continue
            line = f"{label:<26}{word[twice(home, plain)]:<12}"
            if fixed:
                line += f"{'with ' + setting:<25} {word[twice(home, fixed)]}"
            print(line.rstrip(), flush=True)
