"""Make the archived releases that the other programs open: five versions of Larkspur and one candidate, in archive/.

Larkspur is invented, the Pillow inside is real. pip fetches Pillow's packages for Windows (about 14 MB), and
make_old_release.py packs a release around each of them.
"""
import subprocess, sys, tempfile
from pathlib import Path

RELEASES = [                                     # Larkspur, Pillow, the Python it is for, what to leave out
    ("1.8.0", "8.4.0", "39"), ("2.0.0", "9.1.1", "310"), ("2.2.0", "9.5.0", "311"),
    ("2.2.1-rc1", "9.5.0", "311", "PIL/_webp"), ("2.4.0", "10.0.0", "311"), ("2.4.1", "10.0.0", "311"),
]
HERE = Path(__file__).parent

if __name__ == "__main__":
    (HERE / "archive").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as wheels:
        for version, pillow, python, *leave_out in RELEASES:
            subprocess.run([sys.executable, "-m", "pip", "download", "--quiet", "--disable-pip-version-check", "--no-deps",
                            "--only-binary=:all:", "--platform", "win_amd64", "--implementation", "cp",
                            "--python-version", python, "-d", wheels, f"Pillow=={pillow}"], check=True)
            wheel, = Path(wheels).glob(f"[Pp]illow-{pillow}-cp{python}-*win_amd64.whl")
            subprocess.run([sys.executable, HERE / "make_old_release.py", wheel, version, *leave_out], check=True)
