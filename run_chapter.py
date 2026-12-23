"""Run every program of a chapter, each in a clean copy of the chapter's folder.

    python run_chapter.py ch01 [ch02 ...]

A program passes if it ends without an error. Files that only hold functions for other programs do nothing and pass.
Two files in a chapter's folder can say more, both optional:

    skip.json    programs that aren't run, and why: {"a.py": "reason"}, or only on some systems: {"b.py": {"Windows": "reason",
                 "macOS": "reason", "Linux": "reason"}}, or only where something is missing: {"c.py": {"needs": ["gcc", "import PIL"]}}
    run.json     command lines that belong together: {"first.py": 0, "second.py --with arguments": 1}. They run in this order
                 in one copy of the folder, and each has to end with the exit status given here. null stands for any.
"""
import importlib.util, json, os, platform, shlex, shutil, subprocess, sys, tempfile, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ENV = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUNBUFFERED": "1"}
SYSTEM = {"Darwin": "macOS"}.get(platform.system(), platform.system())
LIMIT = int(os.environ.get("LIMIT", 900))                 # seconds for one program
sys.stdout.reconfigure(encoding="utf-8")                  # Windows would use an older set of characters
failed = []


def read(file: Path) -> dict:
    return json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}


def there(thing: str) -> bool:
    """A command on the PATH or, written as "import name", a Python package."""
    return bool(importlib.util.find_spec(thing[7:]) if thing.startswith("import ") else shutil.which(thing))


def why_not(command: str, skip: dict) -> str | None:
    """The reason to skip a command line on this machine, if there is one."""
    program = shlex.split(command)[0]
    rule = skip.get(command, skip.get(program, {}))
    if isinstance(rule, str):
        return rule
    needs = [*rule.get("needs", ()), *([] if program.endswith(".py") else [program])]
    missing = [thing.removeprefix("import ") for thing in needs if not there(thing)]
    return rule.get(SYSTEM) or (f"{' and '.join(missing)} not found" if missing else None)


def run(command: str, work: Path) -> tuple:
    program, *arguments = shlex.split(command)
    start = [sys.executable, program] if program.endswith(".py") else [shutil.which(program)]
    try:
        done = subprocess.run([*start, *arguments], cwd=work, env=ENV, timeout=LIMIT, stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
        return done.returncode, done.stdout
    except subprocess.TimeoutExpired as late:
        said = late.stdout or b""                          # bytes, but text on Windows
        return f"no end after {LIMIT} s", said if isinstance(said, str) else said.decode("utf-8", "replace")


for chapter in (name.strip("/\\") for name in sys.argv[1:]):
    folder = ROOT / chapter
    skip, together = read(folder / "skip.json"), read(folder / "run.json")
    named = {shlex.split(command)[0] for command in together}
    groups = [{file.name: 0} for file in sorted(folder.glob("*.py")) if file.name not in named] + [together]
    for group in groups:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            work = Path(tmp) / chapter
            shutil.copytree(folder, work, ignore=shutil.ignore_patterns("__pycache__", ".venv"))
            for command, expected in group.items():
                label = f"{chapter}/{command}"
                if reason := why_not(command, skip):
                    print(f"== {label}: skipped, {reason}\n", flush=True)
                    continue
                started = time.monotonic()
                code, output = run(command, work)
                good = code == expected or expected is None and isinstance(code, int)
                print(f"== {label}: {'ok' if good else f'FAILED ({code})'}, {time.monotonic() - started:.1f} s\n{output}", flush=True)
                if not good:
                    failed.append(label)
print(f"{len(failed)} failed: {', '.join(failed)}" if failed else "all passed")
sys.exit(bool(failed))
