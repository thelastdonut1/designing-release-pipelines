"""Two machines build the same commit. One of them changes a file while the compiler is running and puts it back.

Which checks notice? The compiler here is Python's own: it turns app.py into bytecode. An HMAC stands in for
the code-signing service, which signs whatever the build machine sends it. Bytecode differs between versions of
Python, so the last column does too. The ones in the book come from Python 3.13.
"""
import hashlib, hmac, marshal, shutil, subprocess, tempfile
from pathlib import Path

EXTRA = 'print("a line that is in no commit")\n'


def git(*args, cwd):
    return subprocess.run(["git", "-c", "user.name=demo", "-c", "user.email=demo@example.com",
                           "-c", "commit.gpgsign=false", "-c", "core.autocrlf=false", *args],
                          cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def compile_app(source: Path) -> bytes:
    return marshal.dumps(compile((source / "app.py").read_text(), "app.py", "exec"))


def sign(program: bytes) -> str:
    return hmac.new(b"the signing key", program, hashlib.sha256).hexdigest()


def honest_machine(source: Path) -> bytes:
    return compile_app(source)


def bad_machine(source: Path) -> bytes:
    app = source / "app.py"
    original = app.read_bytes()
    app.write_bytes(original + EXTRA.encode())     # just before the compiler opens the file
    try:
        return compile_app(source)
    finally:
        app.write_bytes(original)                  # just after it has finished


short = lambda data: hashlib.sha256(data).hexdigest()[:8]
home = Path(tempfile.mkdtemp())
(home / "origin").mkdir()
(home / "origin" / "app.py").write_text('print("Larkspur 2.4.1")\n', newline="\n")
for command in (("init", "-q"), ("add", "."), ("commit", "-q", "-m", "Release 2.4.1")):
    git(*command, cwd=home / "origin")

rows = [("machine", "app.py before", "app.py after", "git status", "signature", "program")]
programs = {}
for machine in (honest_machine, bad_machine):
    name = machine.__name__.split("_")[0]
    source = home / name
    git("clone", "-q", str(home / "origin"), str(source), cwd=home)
    before = short((source / "app.py").read_bytes())
    program = programs[name] = machine(source)
    signature = sign(program)
    rows.append((name, before, short((source / "app.py").read_bytes()),
                 git("status", "--porcelain", cwd=source) or "clean",
                 "valid" if hmac.compare_digest(signature, sign(program)) else "INVALID", short(program)))
for row in rows:
    print("  ".join(cell.ljust(width) for cell, width in zip(row, (8, 13, 12, 10, 9, 8))).rstrip())
for name, program in programs.items():
    print(f"\nrunning the {name} machine's program:", flush=True)
    exec(marshal.loads(program))
shutil.rmtree(home, ignore_errors=True)
