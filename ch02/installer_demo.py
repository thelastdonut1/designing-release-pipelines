"""An installer that nobody has to open: hash the files while they still lie in a folder.

    python installer_demo.py       works in a temporary folder

The setup.exe here is a stand-in, a few made-up bytes, because the record never looks inside it. What an installer
puts on the disk are the files of that folder, unchanged. ../ch07/gate.py compares the two for real packages.
"""
import json, subprocess, sys, tempfile
from pathlib import Path

RECORD = Path(__file__).with_name("release_record.py").resolve()
COMMIT = "3f0fbacbbf3fd2021faf5fcbd47cdc59b250d62e"

with tempfile.TemporaryDirectory() as folder:
    work = Path(folder)

    def record(*arguments: str) -> str:
        return subprocess.run([sys.executable, RECORD, *arguments], cwd=work, capture_output=True, text=True, check=True).stdout

    staged = work / "dist" / "larkspur"
    (staged / "_internal").mkdir(parents=True)
    (staged / "larkspur.exe").write_bytes(b"MZ, the program, signed")
    (staged / "_internal" / "python313.dll").write_bytes(b"MZ, a library that came along")
    (work / "larkspur-2.4.1-setup.exe").write_bytes(b"MZ, an installer that only its own maker can read")

    blind = json.loads(record("make", "2.4.1", COMMIT, "1841", "*-setup.exe"))
    line = record("make", "2.4.1", COMMIT, "1841", "larkspur-2.4.1-setup.exe=dist/larkspur")
    print("asked about the installer alone:  contains", blind["files"][0]["contains"])
    print("told which folder went into it:   contains", [file["name"] for file in json.loads(line)["files"][0]["contains"]])

    (work / "releases.jsonl").write_text(line)
    (work / "from_a_customer.exe").write_bytes((staged / "larkspur.exe").read_bytes())
    print("\n$ python release_record.py whatis releases.jsonl from_a_customer.exe")
    print(record("whatis", "releases.jsonl", "from_a_customer.exe").rstrip())
