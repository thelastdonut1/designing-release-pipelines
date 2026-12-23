"""repeatable.py, the version for readers, with PyInstaller on a real machine: do two folders give the same bytes, and which files does it pack?"""
import hashlib, os, platform, shutil, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
WHO = {"GIT_AUTHOR_NAME": "Ana", "GIT_AUTHOR_EMAIL": "ana@example.com", "GIT_COMMITTER_NAME": "Ana", "GIT_COMMITTER_EMAIL": "ana@example.com",
       "GIT_AUTHOR_DATE": "2026-12-22T12:00:00Z", "GIT_COMMITTER_DATE": "2026-12-22T12:00:00Z"}
print(platform.platform(), "Python", platform.python_version())


def run(command, folder):
    done = subprocess.run([str(word) for word in command], cwd=folder, env=os.environ | WHO, capture_output=True, text=True, errors="replace")
    if done.returncode:
        raise SystemExit(f"{command}\n{done.stdout[-3000:]}\n{done.stderr[-3000:]}")
    return done.stdout.strip()


def contents(folder: Path) -> dict:
    return {path.relative_to(folder).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest() for path in sorted(folder.rglob("*")) if path.is_file()}


def build(folder: str, *options) -> dict:
    work = Path(tempfile.mkdtemp()) / folder
    shutil.copytree(HERE / "app", work)
    for command in (["git", "init", "-q"], ["git", "add", "."], ["git", "commit", "-q", "-m", "Larkspur"], ["pyi-makespec", *options, "larkspur.py"]):
        run(command, work)
    run([sys.executable, HERE / "repeatable.py", "pyinstaller", "--clean", "larkspur.spec"], work)
    program = next(path for path in (work / "dist").rglob("larkspur*") if path.is_file())
    print(f"   {folder}: says {run([program], work).splitlines()[-1]!r}")
    return contents(work / "dist")


for options in ((), ("--onefile",)):
    print("pyi-makespec", *options)
    one, two = build("one", *options), build("a longer name for two", *options)
    different = [name for name in one.keys() | two.keys() if one.get(name) != two.get(name)]
    print(f"   {len(one)} files, {len(one.keys() - set(different))} the same in both folders; different: {different or 'none'}")
    print(f"   from Microsoft's runtime: {[name for name in one if 'ucrt' in name.lower() or 'api-ms' in name.lower()] or 'none'}")
