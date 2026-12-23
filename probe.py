"""Small questions for one system each. For the test branch only."""
import os, subprocess, sys, tempfile, time
from pathlib import Path
WIN, MAC = os.name == "nt", sys.platform == "darwin"
sys.path.insert(0, str(Path(__file__).resolve().parent / "ch03"))
import toolchains as tc
from toolchains import C, SOURCE_TIME, cc, run, twice

def ask(label, build):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
        try: verdict = "same" if twice(Path(t), build) else "different"
        except Exception as error: verdict = "FAILED " + str(error).replace("\n", " ")[-160:]
    print(f"  {label:78}{verdict}", flush=True)

def gcc(name, *flags, after=None, **env):
    def build(d):
        run(d, name, "-O2", *[f.format(d=d) for f in flags], "main.c", "-o", "c.out", **env)
        if after: after(d)
        return d / "c.out"
    return build

print("== probe/builds that repeat: ok, 0 s")
PREFIX = "-ffile-prefix-map={d}=."
if WIN:
    for name in ("gcc", "clang"):
        print(name, "is for", subprocess.run([name, "-dumpmachine"], capture_output=True, text=True).stdout.strip())
    ask("gcc -O2", gcc("gcc")); ask("gcc -O2, SOURCE_DATE_EPOCH", gcc("gcc", SOURCE_DATE_EPOCH=SOURCE_TIME))
    ask("gcc -O2 -Wl,--no-insert-timestamp", gcc("gcc", "-Wl,--no-insert-timestamp"))
    ask("gcc -O2 -g -ffile-prefix-map -Wl,--no-insert-timestamp", gcc("gcc", "-g", PREFIX, "-Wl,--no-insert-timestamp"))
    ask("clang -O2", gcc("clang")); ask("clang -O2 -Wl,/Brepro", gcc("clang", "-Wl,/Brepro"))
    ask("clang -O2 -g -ffile-prefix-map -Wl,/Brepro", gcc("clang", "-g", PREFIX, "-Wl,/Brepro"))
    ask("clang -O2 -g -ffile-prefix-map -Wl,/Brepro -Wl,/pdbaltpath:c.pdb", gcc("clang", "-g", PREFIX, "-Wl,/Brepro", "-Wl,/pdbaltpath:c.pdb"))
    ask("cargo build --release", tc.cargo); ask("cargo build --release, link-arg=/Brepro", lambda d: tc.cargo(d, RUSTFLAGS="-Clink-arg=/Brepro"))
    def lib(d):
        home = d / "cargo-home"; run(d / "lib", "cargo", "fetch", "--quiet", CARGO_HOME=str(home))
        flags = " ".join(f"--remap-path-prefix={r}{os.sep}=registry/" for r in (home / "registry" / "src").iterdir())
        return tc.cargo(d / "lib", CARGO_HOME=str(home), RUSTFLAGS=flags + " -Clink-arg=/Brepro")
    ask("cargo, one library, --remap-path-prefix and link-arg=/Brepro", lib)
if MAC:
    ask("clang -O2", gcc("clang")); ask("clang -O2 -g -ffile-prefix-map", gcc("clang", "-g", PREFIX))
    ask("... and ZERO_AR_DATE=1", gcc("clang", "-g", PREFIX, ZERO_AR_DATE="1"))
    ask("... and -Wl,-reproducible", gcc("clang", "-g", PREFIX, "-Wl,-reproducible"))
    ask("... and -save-temps=obj -Wl,-oso_prefix,{d}/ and ZERO_AR_DATE=1", gcc("clang", "-g", PREFIX, "-save-temps=obj", "-Wl,-oso_prefix,{d}/", ZERO_AR_DATE="1"))
    ask("... and -save-temps=obj -Wl,-oso_prefix,{d}/ -Wl,-reproducible", gcc("clang", "-g", PREFIX, "-save-temps=obj", "-Wl,-oso_prefix,{d}/", "-Wl,-reproducible"))
    ask("... and strip -S afterwards", gcc("clang", "-g", PREFIX, after=lambda d: run(d, "strip", "-S", "c.out")))
    ask("... and -Wl,-S", gcc("clang", "-g", PREFIX, "-Wl,-S"))
    with tempfile.TemporaryDirectory() as t:
        d = Path(t); (d / "main.c").write_text(C); gcc("clang", "-g")(d)
        print("  what -g leaves in the program:", [l.split(None, 1)[-1][-90:] for l in subprocess.run(["nm", "-ap", "c.out"], cwd=d, capture_output=True, text=True).stdout.splitlines() if " OSO " in l or " SO " in l][:4])
if WIN:
    print("\n== probe/a folder that nobody may write to: ok, 0 s")
    d = Path(tempfile.mkdtemp())
    print("chmod 0o555, then a new file:", end=" ")
    d.chmod(0o555)
    try: (d / "a").touch(); print("works")
    except OSError as e: print(type(e).__name__)
    subprocess.run(["icacls", d, "/deny", "*S-1-1-0:(WD)"], check=True, capture_output=True)
    for python in (sys.executable, *sys.argv[1:]):
      print("  Python", subprocess.run([python, "-c", "import platform; print(platform.python_version())"], capture_output=True, text=True).stdout.strip())
      for what, code in (("open()", "open(sys.argv[1] + '/b', 'w')"), ("tempfile.TemporaryFile", "tempfile.TemporaryFile(dir=sys.argv[1])"), ("tempfile.mkstemp", "tempfile.mkstemp(dir=sys.argv[1])")):
        began = time.monotonic()
        try:
            done = subprocess.run([python, "-c", f"import sys, tempfile\ntry: {code}; print('works')\nexcept OSError as e: print(type(e).__name__, e.strerror)", str(d)], capture_output=True, text=True, timeout=45)
            said = (done.stdout + done.stderr[-200:]).strip()
        except subprocess.TimeoutExpired: said = "STILL TRYING after 45 seconds"
        print(f"{what:24} in a folder with a rule against new files: {said} ({time.monotonic() - began:.1f} s)", flush=True)
print("\nall passed")
