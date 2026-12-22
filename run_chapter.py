"""Run every program of a chapter, each in a clean copy of the chapter's folder.

    python run_chapter.py ch01 [ch02 ...]

A program passes if it ends without an error. Files that only hold functions for other programs do nothing and pass.
A chapter can name programs to skip, and why, in a file called skip.json: {"program.py": "reason"}.
"""
import json, os, shutil, subprocess, sys, tempfile, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ENV = {**os.environ, "PYTHONUTF8": "1", "PYTHONUNBUFFERED": "1"}
failed = []
for chapter in (name.strip("/\\") for name in sys.argv[1:]):
    folder = ROOT / chapter
    skip = json.loads((folder / "skip.json").read_text()) if (folder / "skip.json").exists() else {}
    for program in sorted(folder.glob("*.py")):
        label = f"{chapter}/{program.name}"
        if program.name in skip:
            print(f"== {label}: skipped, {skip[program.name]}\n", flush=True)
            continue
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            work = Path(tmp) / chapter
            shutil.copytree(folder, work, ignore=shutil.ignore_patterns("__pycache__", ".venv"))
            started = time.monotonic()
            try:
                run = subprocess.run([sys.executable, program.name], cwd=work, env=ENV, timeout=300,
                                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                                     errors="replace")
                code, output = run.returncode, run.stdout
            except subprocess.TimeoutExpired as late:
                code, output = "no end after 300 s", (late.stdout or b"").decode("utf-8", "replace")
        print(f"== {label}: {'ok' if code == 0 else f'FAILED ({code})'}, {time.monotonic() - started:.1f} s\n{output}", flush=True)
        if code != 0:
            failed.append(label)
print(f"{len(failed)} failed: {', '.join(failed)}" if failed else "all passed")
sys.exit(bool(failed))
