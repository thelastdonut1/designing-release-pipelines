"""Upgrade to 2.4.1 from every old version, twice: once with a hand-written list of files to delete, and once
with the list that the old version left behind when it was installed.

Larkspur loads every plugin_*.py in its folder, as many programs do. Version 2.3.0 dropped the spelling plugin,
and its installer deleted the file. The 2.4.x installers only delete what 2.3.0 had and they don't.
"""
import json, os, subprocess, sys, tempfile
from pathlib import Path

MAIN = ("import engine, importlib, pathlib\n"
        "for plugin in sorted(pathlib.Path(__file__).parent.glob('plugin_*.py')):\n"
        "    importlib.import_module(plugin.stem).start(engine)\n"
        "print('larkspur {0} starts')\n")
OLD_ENGINE, NEW_ENGINE = "def words(text): return text.split()\n", "def tokens(text): return text.split()\n"
SPELLING = "def start(engine): engine.words('spelling')\n"
EXPORT = "def start(engine): pass\n"
RELEASES = {
    "2.2.0": {"larkspur.py": MAIN.format("2.2.0"), "engine.py": OLD_ENGINE, "plugin_spelling.py": SPELLING},
    "2.3.0": {"larkspur.py": MAIN.format("2.3.0"), "engine.py": OLD_ENGINE, "legacy.py": "# old format\n"},
    "2.4.0": {"larkspur.py": MAIN.format("2.4.0"), "engine.py": NEW_ENGINE, "plugin_export.py": EXPORT},
    "2.4.1": {"larkspur.py": MAIN.format("2.4.1"), "engine.py": NEW_ENGINE, "plugin_export.py": EXPORT},
}
DELETE_BY_HAND = {"2.3.0": ["plugin_spelling.py"], "2.4.0": ["legacy.py"], "2.4.1": ["legacy.py"]}


def install(folder: Path, version: str, by_record: bool):
    record = folder / "installed.json"
    before = json.loads(record.read_text()) if by_record and record.exists() else DELETE_BY_HAND.get(version, [])
    for name in before:
        if name not in RELEASES[version]:
            (folder / name).unlink(missing_ok=True)
    for name, text in RELEASES[version].items():
        (folder / name).write_text(text)
    record.write_text(json.dumps(sorted(RELEASES[version])))


def start(folder: Path) -> str:
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    done = subprocess.run([sys.executable, folder / "larkspur.py"], env=env, capture_output=True, text=True)
    return done.stdout.strip() if done.returncode == 0 else done.stderr.strip().split("\n")[-1]


def upgrade(path: list, by_record: bool) -> str:
    with tempfile.TemporaryDirectory() as tmp:
        for version in path:
            install(Path(tmp), version, by_record)
        extra = {f.name for f in Path(tmp).iterdir()} - set(RELEASES[path[-1]]) - {"installed.json"}
        return start(Path(tmp)) + (f"\n{'':28}left over: {', '.join(sorted(extra))}" if extra else "")


if __name__ == "__main__":
    paths = [["2.4.0", "2.4.1"], ["2.3.0", "2.4.1"], ["2.2.0", "2.3.0", "2.4.1"], ["2.2.0", "2.4.1"]]
    for title, by_record in (("delete list written by hand", False), ("delete list recorded at install time", True)):
        print(title)
        for path in paths:
            print(f"  {' -> '.join(path):26}{upgrade(path, by_record)}")
