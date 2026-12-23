"""One signature for a whole release: a list of names and hashes, signed with minisign.

    python signed_list.py path/to/minisign        # we used 2.0.1, built from source

Works the same for public and private projects, online and offline. Needs Python and the minisign program.
Run the check in a folder that nobody else can write to: swap_during_check.py shows why.
"""
import hashlib, os, shutil, subprocess, sys, tempfile
from pathlib import Path


def full_path(name: str) -> str:
    """Asked for a bare name, Windows starts a program that lies in the current folder first, and that may be a download."""
    found = shutil.which(name)
    if not found:
        sys.exit(f"there is no {name} here")
    path = Path(found).resolve()
    if name == Path(name).name and path.parent == Path.cwd():
        sys.exit(f"refused: {path} lies in the current folder. If you trust it, give its path")
    return str(path)


MINISIGN = full_path(sys.argv[1] if len(sys.argv) > 1 else "minisign")


def minisign(*arguments, folder: Path) -> subprocess.CompletedProcess:
    environment = {**os.environ, "MINISIGN_CONFIG_DIR": str(folder)}
    return subprocess.run([MINISIGN, *map(str, arguments)], cwd=folder, env=environment, capture_output=True)


def sha256(file: Path) -> str:
    return hashlib.sha256(file.read_bytes()).hexdigest()


def publish(release: Path, keys: Path, version: str) -> None:
    """The publisher's side: write the list, sign the list."""
    lines = [f"{sha256(file)}  {file.name}\n" for file in sorted(release.iterdir())]
    (release / "SHA256SUMS").write_bytes("".join(lines).encode())
    minisign("-S", "-s", keys / "minisign2.key", "-t", f"Larkspur {version}", "-m", "SHA256SUMS",
             folder=release).check_returncode()


# The customer's side: accept a file only if a list signed with this key gives it this name and this hash.
def check(folder: Path, name: str, public_key: str) -> str:
    signed = minisign("-V", "-q", "-o", "-m", "SHA256SUMS", "-P", public_key, folder=folder)
    if signed.returncode != 0:
        return "refused: the list isn't signed with the key we expect"
    lines = signed.stdout.decode().splitlines()            # printed only if it passed
    hashes = {file: digest for digest, file in (line.split("  ") for line in lines)}
    if name not in hashes:
        return f"refused: the list names no {name}"
    if sha256(folder / name) != hashes[name]:
        return "refused: the hash isn't the one in the list"
    return "accepted"


def new_keys(folder: Path) -> str:
    folder.mkdir()
    minisign("-G", "-W", folder=folder).check_returncode()   # -W: no password, for this demonstration only
    return (folder / "minisign2.pub").read_text().splitlines()[-1]


if __name__ == "__main__":
    work = Path(tempfile.mkdtemp())
    ours, theirs = new_keys(work / "ours"), new_keys(work / "theirs")
    old, new = "larkspur-2.3.0-setup.exe", "larkspur-2.4.1-setup.exe"
    for version, name, content in (("2.3.0", old, b"the installer with the bug"), ("2.4.1", new, b"the fixed installer")):
        (work / version).mkdir()
        (work / version / name).write_bytes(content)
        publish(work / version, work / "ours", version)
    print((work / "2.4.1" / "SHA256SUMS").read_text().strip())
    print()

    def copy(version: str, label: str) -> Path:
        return Path(shutil.copytree(work / version, work / label))

    genuine = work / "2.4.1"
    renamed = copy("2.3.0", "renamed")
    (renamed / old).rename(renamed / new)
    damaged = copy("2.4.1", "damaged")
    (damaged / new).write_bytes(b"something nastier")
    edited = copy("2.4.1", "edited")
    (edited / new).write_bytes(b"something nastier")
    (edited / "SHA256SUMS").write_bytes(f"{sha256(edited / new)}  {new}\n".encode())
    resigned = copy("2.4.1", "resigned")
    (resigned / new).write_bytes(b"something nastier")
    (resigned / "SHA256SUMS").unlink()
    (resigned / "SHA256SUMS.minisig2").unlink()
    publish(resigned, work / "theirs", "2.4.1")

    for label, folder in (("as published", genuine), ("2.3.0 with its own list, file renamed", renamed),
                          ("installer replaced", damaged), ("installer replaced, list edited", edited),
                          ("all of it replaced, new signature", resigned)):
        print(f"{label:39}{check(folder, new, ours)}")
    print(f"{'the last one, by the key beside it':39}{check(resigned, new, theirs)}")
