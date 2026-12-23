"""Two things that a build put into a package without being asked. Needs pip, npm and the network.

First: which program built this wheel? Second: what date does npm give every file?
"""
import re, shutil, subprocess, sys, tarfile, tempfile, time, zipfile
from pathlib import Path

PROJECT = '[build-system]\nrequires = ["%s"]\nbuild-backend = "setuptools.build_meta"\n' \
          '[project]\nname = "larkspur"\nversion = "2.4.1"\n'


def built_by(folder: Path, requires: str) -> str:
    (folder / "larkspur").mkdir(parents=True)
    (folder / "larkspur" / "__init__.py").write_text("\n")
    (folder / "pyproject.toml").write_text(PROJECT % requires)
    subprocess.run([sys.executable, "-m", "pip", "wheel", "--quiet", "--no-deps", "--disable-pip-version-check",
                    "--wheel-dir", f"{folder}-out", "."], cwd=folder, check=True)
    with zipfile.ZipFile(next(Path(f"{folder}-out").glob("*.whl"))) as z:
        note = z.read(next(n for n in z.namelist() if n.endswith("/WHEEL"))).decode()
    return re.search(r"Generator: (.*)", note).group(1)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as t:
        root = Path(t)
        for n, requires in enumerate(("setuptools", "setuptools==80.9.0")):
            print(f"asked for {requires:<20} built by {built_by(root / str(n), requires)}")
        (root / "package.json").write_text('{"name": "larkspur", "version": "2.4.1"}\n')
        subprocess.run([shutil.which("npm"), "pack", "--silent"], cwd=root, check=True, stdout=subprocess.DEVNULL)
        with tarfile.open(root / "larkspur-2.4.1.tgz") as z:
            print("npm's date:", {time.strftime("%Y-%m-%d", time.gmtime(m.mtime)) for m in z.getmembers()})
