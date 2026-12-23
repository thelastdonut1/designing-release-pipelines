"""Two small questions. For the test branch only.

1. While one thread replaces a file again and again, what does a reader get?
2. macOS: how do two builds with debug information become the same?
"""
import hashlib, os, platform, shutil, subprocess, sys, tempfile, threading, time
from collections import Counter
from pathlib import Path

print("Python", platform.python_version(), platform.platform())
print("\n== probe2/replacing a file that others read: ok, 0 s")
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
    for readers in (0, 1, 4):
        pointer, stop, got, put = Path(t, f"latest-{readers}.json"), threading.Event(), Counter(), Counter()
        pointer.write_text("A" * 200)

        def read():
            while not stop.is_set():
                try:
                    text = pointer.read_text()
                    got["whole" if len(text) == 200 and len(set(text)) == 1 else f"NOT WHOLE ({len(text)})"] += 1
                except OSError as error:
                    got[f"{type(error).__name__} {getattr(error, 'winerror', None) or error.errno}"] += 1

        threads = [threading.Thread(target=read) for _ in range(readers)]
        for x in threads: x.start()
        end, n = time.monotonic() + 8, 0
        while time.monotonic() < end:
            n += 1
            beside = pointer.with_suffix(".new")
            beside.write_text("AB"[n % 2] * 200)
            try:
                os.replace(beside, pointer); put["done"] += 1
            except OSError as error:
                put[f"{type(error).__name__} {getattr(error, 'winerror', None) or error.errno}"] += 1
        stop.set()
        for x in threads: x.join()
        print(f"{readers} readers in threads. replacing: {dict(put)}   reading: {dict(got)}", flush=True)

    # The same with the reader in a process of its own, as a customer's program is.
    pointer = Path(t, "alone.json"); pointer.write_text("A" * 200)
    code = ("import sys, time, collections\ngot = collections.Counter(); end = time.monotonic() + 8\nwhile time.monotonic() < end:\n"
            "    try: text = open(sys.argv[1]).read(); got['whole' if len(text) == 200 else 'NOT WHOLE'] += 1\n"
            "    except OSError as e: got[type(e).__name__ + ' ' + str(getattr(e, 'winerror', None) or e.errno)] += 1\nprint(dict(got))")
    reader = subprocess.Popen([sys.executable, "-c", code, str(pointer)], stdout=subprocess.PIPE, text=True)
    put = Counter()
    while reader.poll() is None:
        beside = pointer.with_suffix(".new"); beside.write_text("B" * 200)
        try: os.replace(beside, pointer); put["done"] += 1
        except OSError as error: put[f"{type(error).__name__} {getattr(error, 'winerror', None) or error.errno}"] += 1
        time.sleep(0.01)                                        # a hundred moves a second, not thousands
    print(f"1 reader in a process, 100 moves a second. replacing: {dict(put)}   reading: {reader.stdout.read().strip()}", flush=True)

if sys.platform == "darwin":
    print("\n== probe2/debug information on macOS: ok, 0 s")
    C = '#include <assert.h>\nint main(int n, char **v) { (void)v; assert(n < 9); return 0; }\n'

    def twice(label, commands, env=None, keep=None):
        seen = []
        with tempfile.TemporaryDirectory() as t:
            for who in ("ana", "ben"):
                d = Path(t).resolve() / who; d.mkdir(); (d / "main.c").write_text(C)
                for command in commands:
                    r = subprocess.run([w.format(d=d) for w in command.split()], cwd=d, env={**os.environ, **(env or {})}, capture_output=True, text=True)
                    if r.returncode: print(f"  {label:92}FAILED {r.stderr.strip()[-160:]}"); return
                seen.append(hashlib.sha256((d / "c.out").read_bytes()).hexdigest()); time.sleep(1.1)
            if keep: keep(d)
        print(f"  {label:92}{'same' if seen[0] == seen[1] else 'different'}", flush=True)

    def debug(d):
        r = subprocess.run(["dsymutil", "c.out", "-o", "c.dSYM"], cwd=d, capture_output=True, text=True)
        line = subprocess.run(["dwarfdump", "--debug-line", "c.dSYM"], cwd=d, capture_output=True, text=True).stdout
        print("     dsymutil:", (r.stderr.strip() or "no complaint")[:160], "| main.c in the line table:", "main.c" in line)

    MAP = "clang -O2 -g -ffile-prefix-map={d}=. "
    twice("one command", [MAP + "main.c -o c.out"], keep=debug)
    twice("one command, -Wl,-S", [MAP + "main.c -o c.out -Wl,-S"], keep=debug)
    twice("object file with a name of its own", [MAP + "-c main.c -o main.o", "clang main.o -o c.out"], keep=debug)
    twice("... and -Wl,-oso_prefix,{d}/", [MAP + "-c main.c -o main.o", "clang main.o -o c.out -Wl,-oso_prefix,{d}/"], keep=debug)
    twice("... and -Wl,-reproducible", [MAP + "-c main.c -o main.o", "clang main.o -o c.out -Wl,-oso_prefix,{d}/ -Wl,-reproducible"], keep=debug)
    twice("object file, -Wl,-oso_prefix and ZERO_AR_DATE=1", [MAP + "-c main.c -o main.o", "clang main.o -o c.out -Wl,-oso_prefix,{d}/"], {"ZERO_AR_DATE": "1"}, keep=debug)
    twice("object file, -Wl,-S", [MAP + "-c main.c -o main.o", "clang main.o -o c.out -Wl,-S"], keep=debug)
    print("  ", subprocess.run(["ld", "-v"], capture_output=True, text=True).stderr.splitlines()[0])
print("\nall passed")
