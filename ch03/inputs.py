"""Write down what a build used, as a file that is kept next to its output.

    python inputs.py SOURCE_FOLDER OUTPUT [LOCKFILE ...]
    python inputs.py . dist requirements.txt > build-record.json

OUTPUT is the file or the folder that the build made. A source file that was never added to Git counts as an
uncommitted change, because a build can compile it. So the files that the build itself makes have to be listed in
.gitignore, and build-record.json too. "compiler" is what gcc says: ask for yours, or take the line out if there is none,
as with PyInstaller. Two entries come from variables that the build sets: SOURCE_DATE_EPOCH, and CACHE_HIT (yes or no).
"""
import hashlib, json, os, platform, subprocess, sys
from pathlib import Path

UNKNOWN = "unknown"


def ask(*cmd) -> str | None:
    """What a command prints, or None if it isn't here or fails."""
    try:
        return subprocess.run([str(c) for c in cmd], check=True, capture_output=True, text=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def made(output: Path) -> dict[str, str]:
    """The hash of the file, or of every file in it if the output is a folder."""
    files = [p for p in sorted(output.rglob("*"), key=Path.as_posix) if p.is_file()] if output.is_dir() else [output]
    if not files:
        sys.exit(f"there is nothing in {output}")
    return {p.relative_to(output.parent).as_posix(): sha256(p) for p in files}


def from_ci(*names: str) -> str:
    """Values that a build service puts in the environment. GitHub sets all of the ones used here."""
    values = [os.environ.get(n) for n in names]
    return " ".join(values) if all(values) else UNKNOWN


def inputs(source: Path, output: Path, locks: list[Path]) -> dict:
    changes = ask("git", "-C", source, "status", "--porcelain")
    return {
        "output": made(output),
        "commit": ask("git", "-C", source, "rev-parse", "HEAD") or UNKNOWN,
        "uncommitted changes": UNKNOWN if changes is None else bool(changes),
        "build run": from_ci("GITHUB_REPOSITORY", "GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT"),
        "source time": os.environ.get("SOURCE_DATE_EPOCH", UNKNOWN),
        "machine image": from_ci("ImageOS", "ImageVersion"),
        "compiler": (ask("gcc", "--version") or UNKNOWN).splitlines()[0],
        "C library": " ".join(platform.libc_ver()).strip() or UNKNOWN,
        "Python": platform.python_version(),
        "locked dependencies": {p.name: sha256(p) for p in locks},
        "restored from a cache": os.environ.get("CACHE_HIT", UNKNOWN),
    }


if __name__ == "__main__":
    source, output, *locks = map(Path, sys.argv[1:])
    rows = (f"  {json.dumps(k)}: {json.dumps(v)}" for k, v in inputs(source, output, locks).items())
    print("{\n" + ",\n".join(rows) + "\n}")
