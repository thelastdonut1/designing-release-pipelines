"""Change one line of a program and see how much of the package a block map can reuse.

The package is a big runtime that did not change (the node program itself) and some JavaScript that did
(electron-builder's own files), packed in three ways. blocks.mjs does the cutting and comparing.
Setup: npm install app-builder-lib@27.0.0-alpha.18, then set NODE_MODULES to the node_modules folder.
"""
import io, os, shutil, subprocess, sys, tarfile, tempfile, zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
NODE = Path(shutil.which("node")).resolve()
RUNTIME = max([NODE, *NODE.parent.parent.glob("lib/libnode*")], key=lambda file: file.stat().st_size)   # Homebrew splits it
SCRIPTS = Path(os.environ["NODE_MODULES"]) / "app-builder-lib" / "dist"


def contents(changed: bool) -> list[tuple[str, bytes]]:
    files = [(p.relative_to(SCRIPTS).as_posix(), p.read_bytes()) for p in sorted(SCRIPTS.rglob("*.js"))]
    if changed:
        middle = len(files) // 2
        name, data = files[middle]
        half = data.index(b"\n", len(data) // 2)
        files[middle] = (name, data[:half] + b"\n// one more line" + data[half:])
    return files + [("runtime", RUNTIME.read_bytes())]


def tar(files, mode: str) -> bytes:
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode=mode) as archive:
        for name, data in files:
            entry = tarfile.TarInfo(name)
            entry.size = len(data)
            archive.addfile(entry, io.BytesIO(data))
    return out.getvalue()


def zipped(files) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in files:
            archive.writestr(zipfile.ZipInfo(name), data, zipfile.ZIP_DEFLATED)
    return out.getvalue()


PACKINGS = {"not compressed (tar)": lambda f: tar(f, "w"),
            "each file by itself (zip)": zipped,
            "all in one stream (tar.gz)": lambda f: tar(f, "w:gz")}

with tempfile.TemporaryDirectory() as folder:
    for name, pack in PACKINGS.items():
        old, new = Path(folder, "old"), Path(folder, "new")
        old.write_bytes(pack(contents(False)))
        new.write_bytes(pack(contents(True)))
        said = subprocess.run(["node", HERE / "blocks.mjs", old, new], capture_output=True, text=True, check=True)
        print(f"{name:28}{said.stdout.strip()}", flush=True)
