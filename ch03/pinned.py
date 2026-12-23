"""Pinned by name, pinned by content. Uses the real pip, a folder of packages, and no network.

A package called squeeze 1.0 is replaced by a different file with the same name and version.
"""
import base64, hashlib, re, subprocess, sys, tempfile, zipfile
from pathlib import Path


def make_wheel(folder: Path, max_run: int) -> str:
    """Write squeeze-1.0-py3-none-any.whl by hand and return its SHA-256."""
    files = {
        "squeeze.py": f"MAX_RUN = {max_run}\n",
        "squeeze-1.0.dist-info/METADATA": "Metadata-Version: 2.1\nName: squeeze\nVersion: 1.0\n",
        "squeeze-1.0.dist-info/WHEEL": "Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py3-none-any\n",
    }
    record = ""
    for name, text in files.items():
        digest = base64.urlsafe_b64encode(hashlib.sha256(text.encode()).digest()).rstrip(b"=").decode()
        record += f"{name},sha256={digest},{len(text)}\n"
    files["squeeze-1.0.dist-info/RECORD"] = record + "squeeze-1.0.dist-info/RECORD,,\n"
    out = folder / "squeeze-1.0-py3-none-any.whl"
    with zipfile.ZipFile(out, "w") as z:
        for name, text in files.items():
            z.writestr(zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0)), text)
    return hashlib.sha256(out.read_bytes()).hexdigest()


def install(shop: Path, line: str) -> str:
    with tempfile.TemporaryDirectory() as t:
        wanted = Path(t) / "requirements.txt"
        wanted.write_text(line + "\n")
        r = subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "--no-index", "--no-cache-dir",
                            "--disable-pip-version-check", "--find-links", str(shop), "--target", str(Path(t) / "out"),
                            "-r", str(wanted)], capture_output=True, text=True)
        if r.returncode:
            return "refused: " + re.search(r"THESE PACKAGES DO NOT MATCH THE HASHES", r.stderr).group()
        return "installed, " + (Path(t) / "out" / "squeeze.py").read_text().strip()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as t:
        shop = Path(t)
        by_name = "squeeze==1.0"
        by_content = f"squeeze==1.0 --hash=sha256:{make_wheel(shop, 258)}"
        print("pinned by name    ", install(shop, by_name))
        print("pinned by content ", install(shop, by_content))
        make_wheel(shop, 4)
        print("... squeeze 1.0 is replaced by another file called squeeze 1.0")
        print("pinned by name    ", install(shop, by_name))
        print("pinned by content ", install(shop, by_content))
