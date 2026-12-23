"""Write down what a release consists of, and later work out what a stray file is.

    python release_record.py make 2.4.1 <commit> <build> dist/*   >> releases.jsonl
    python release_record.py make 2.4.1 <commit> <build> larkspur-2.4.1-setup.exe=dist/larkspur   >> releases.jsonl
    python release_record.py whatis releases.jsonl suspicious.exe

The record holds a hash for every published file and for every file inside it, because the thing a
customer can show you is usually the installed program and not the download it came from.
Nobody has to open a Windows installer for that. Name the folder that it is made from, after a "=", once the
files in it are signed.
"""
import glob, hashlib, json, sys
from pathlib import Path
from packages import contents


def entry(name: str, data: bytes) -> dict:
    return {"name": name, "size": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def make(version: str, commit: str, build: str, files: dict[Path, Path | None]) -> dict:
    record = {"version": version, "commit": commit, "build": build, "files": []}
    for path, folder in files.items():         # the folder, if path is an installer
        file = entry(path.name, path.read_bytes())
        try:
            inside = in_folder(folder) if folder else contents(path)
            file["contains"] = [entry(name, data) for name, data in inside]
        except ValueError:
            file["contains"] = None            # we couldn't look, which isn't "empty"
        record["files"].append(file)
    return record


def in_folder(folder: Path) -> list[tuple[str, bytes]]:
    found = [p for p in sorted(folder.rglob("*"), key=Path.as_posix) if p.is_file()]
    if not found:
        sys.exit(f"nothing to record in {folder}")
    return [(p.relative_to(folder).as_posix(), p.read_bytes()) for p in found]


def whatis(data: bytes, records: list[dict]) -> list[str]:
    wanted = hashlib.sha256(data).hexdigest()
    found = []
    for r in records:
        for file in r["files"]:
            origin = f"release {r['version']}, build {r['build']}, commit {r['commit'][:12]}"
            if file["sha256"] == wanted:
                found.append(f"{file['name']}\n    {origin}")
            for inner in file["contains"] or []:
                if inner["sha256"] == wanted:
                    found.append(f"inside {file['name']}\n    {origin}")
    return found


def written_by_a_shell(file: str) -> str:
    """Text from a file made with ">". That is UTF-8, except in Windows PowerShell 5, which writes UTF-16."""
    return Path(file).read_text("utf-16" if Path(file).read_bytes()[:2] == b"\xff\xfe" else "utf-8")


if __name__ == "__main__":
    if len(sys.argv) > 5 and sys.argv[1] == "make":
        files = {}
        for argument in sys.argv[5:]:
            name, _, folder = argument.partition("=")
            for file in sorted(glob.glob(name)) or [name]:             # Windows' shells leave dist/* as it is
                files[Path(file)] = Path(folder) if folder else None
        print(json.dumps(make(*sys.argv[2:5], files)))
    elif len(sys.argv) > 3 and sys.argv[1] == "whatis":
        known = [json.loads(line) for line in written_by_a_shell(sys.argv[2]).splitlines()]
        for path in map(Path, sys.argv[3:]):
            print(path.name)
            for answer in whatis(path.read_bytes(), known) or [f"in none of these {len(known)} records"]:
                print("   ", answer)
    else:
        sys.exit(__doc__)
