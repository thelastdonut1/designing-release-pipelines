"""How little it takes to make two different things share a short ID.

    python short_ids.py            needs git on the PATH, takes a second or two

1. Two different files whose SHA-256 hashes start with the same 8 digits.
2. Two different commits whose IDs start with the same 8 digits, and what git says about them.
Everything is fixed (names, dates, counter), so every run finds the same pairs.
"""
import hashlib, os, subprocess, tempfile, time
from collections.abc import Callable

ENV = os.environ | {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"         # the ID git gives an empty folder


def first_pair(make: Callable[[int], bytes], digest: Callable[[bytes], str], digits: int):
    """Try 0, 1, 2 ... until some result starts with the same digits as an earlier one."""
    seen: dict[str, int] = {}
    n = 0
    while True:
        short = digest(make(n))[:digits]
        if short in seen:
            return seen[short], n
        seen[short] = n
        n += 1


def installer(n: int) -> bytes:
    return f"pretend this is larkspur-setup.exe, build {n}".encode()


def commit(n: int) -> bytes:
    who = "demo <demo@example.com> 1700000000 +0000"
    return f"tree {EMPTY_TREE}\nauthor {who}\ncommitter {who}\n\nRelease candidate {n}\n".encode()


def commit_id(body: bytes) -> str:
    return hashlib.sha1(b"commit %d\0" % len(body) + body).hexdigest()


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


if __name__ == "__main__":
    start = time.perf_counter()
    a, b = first_pair(installer, sha256, 8)
    print(f"files:   pair found after {b + 1:,} tries, {(time.perf_counter() - start) * 1000:.0f} ms")
    for n in (a, b):
        print(f"  build {n:<7} {sha256(installer(n))}")

    start = time.perf_counter()
    a, b = first_pair(commit, commit_id, 8)
    print(f"commits: pair found after {b + 1:,} tries, {(time.perf_counter() - start) * 1000:.0f} ms")
    with tempfile.TemporaryDirectory() as folder:
        def git(*args: str, data: bytes = b"") -> str:
            done = subprocess.run(["git", *args], cwd=folder, env=ENV, input=data, capture_output=True)
            return (done.stdout + done.stderr).decode().strip()
        git("init", "-q")
        git("hash-object", "-t", "tree", "-w", "--stdin")
        for n in (a, b):
            print("  stored", git("hash-object", "-t", "commit", "-w", "--stdin", data=commit(n)))
        short = commit_id(commit(a))[:8]
        print(f"$ git show {short}")
        print(git("show", short))
