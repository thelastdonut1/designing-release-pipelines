"""Chapter 1's packing function, and the same function with the machine taken out of it."""
import hashlib, os, tempfile, time, zipfile
from pathlib import Path, PurePosixPath, PureWindowsPath


def pack_plain(source: Path, out: Path) -> Path:
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for file in sorted(source.rglob("*.py")):
            z.write(file, file.relative_to(source))
    return out


def pack(source: Path, out: Path, when: tuple) -> Path:
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for file in sorted(source.rglob("*.py"), key=Path.as_posix):
            entry = zipfile.ZipInfo(file.relative_to(source).as_posix(), when)
            entry.create_system = 3                   # otherwise 0 on Windows, 3 elsewhere
            entry.external_attr = 0o644 << 16         # the same permissions for every file
            z.writestr(entry, file.read_bytes(), zipfile.ZIP_DEFLATED)
    return out


if __name__ == "__main__":
    when = time.gmtime(1700000000)[:6]                # the time of the commit
    for name, make in (("plain", pack_plain), ("fixed", lambda s, o: pack(s, o, when))):
        seen = []
        with tempfile.TemporaryDirectory() as t:
            for who, umask in (("ana", 0o022), ("ben", 0o002)):
                before = os.umask(umask)
                folder = Path(t) / who
                folder.mkdir()
                (folder / "app.py").write_text("print('hello')\n", newline="\n")
                os.umask(before)
                seen.append(hashlib.sha256(make(folder, Path(t) / f"{who}.zip").read_bytes()).hexdigest()[:12])
                time.sleep(2.1)
        print(f"{name}  ana {seen[0]}  ben {seen[1]}")
    for system, kind in (("Windows", PureWindowsPath), ("elsewhere", PurePosixPath)):       # why pack() has a sort key
        print(f"sorted without a key, {system}:", *sorted(map(kind, ("B.py", "a.py"))))
