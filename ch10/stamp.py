"""A time server for this lab, and the check of its stamps. Needs the openssl program and nothing else.

A real one belongs to somebody else and takes the same request over HTTP (Chapter 9). Ours makes up its key on the spot, so its
stamps are worth nothing outside this folder.
"""
import re, shutil, subprocess
from datetime import datetime, timezone
from pathlib import Path

CONFIG = "[tsa]\ndefault_tsa = here\n[here]\nserial = serial\ndefault_policy = 1.2.3.4\ndigests = sha256\nsigner_digest = sha256\naccuracy = secs:1\n"
HAVE_OPENSSL = shutil.which("openssl") is not None


def openssl(*arguments, cwd: Path) -> str:
    done = subprocess.run(["openssl", *map(str, arguments)], cwd=cwd, capture_output=True, text=True)
    return done.stdout if done.returncode == 0 else ""


def make_clock(folder: Path) -> None:
    """The time server's key and certificate. Only the certificate leaves this folder."""
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "tsa.cnf").write_text(CONFIG)
    openssl("req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "3650", "-subj", "/CN=somebody else's clock", "-keyout", "clock.key",
            "-out", "clock.crt", "-addext", "extendedKeyUsage=critical,timeStamping", cwd=folder)


def stamp(file: Path, out: Path, clock: Path) -> None:
    openssl("ts", "-query", "-data", file.resolve(), "-sha256", "-cert", "-out", "question.tsq", cwd=clock)
    openssl("ts", "-reply", "-config", "tsa.cnf", "-queryfile", "question.tsq", "-signer", "clock.crt", "-inkey", "clock.key",
            "-out", out.resolve(), cwd=clock)


def stamped_on(file: Path, answer: Path, certificate: Path) -> str:
    """The day on which the server saw exactly this file, or "" if the stamp isn't for it."""
    if "OK" not in openssl("ts", "-verify", "-data", file.resolve(), "-in", answer.resolve(), "-CAfile", certificate.resolve(), cwd=file.parent):
        return ""
    when = re.search(r"Time stamp: (\w+ +\d+ [\d:]+ \d{4})", openssl("ts", "-reply", "-in", answer.resolve(), "-text", cwd=file.parent))
    return datetime.strptime(when.group(1), "%b %d %H:%M:%S %Y").replace(tzinfo=timezone.utc).date().isoformat()


if __name__ == "__main__":
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        clock, file, other = Path(d) / "clock", Path(d) / "release.json.sig", Path(d) / "another.sig"
        file.write_bytes(b"a signature"); other.write_bytes(b"one that somebody made later")
        if HAVE_OPENSSL:
            make_clock(clock)
            stamp(file, Path(d) / "release.json.tsr", clock)
            for f in (file, other):
                print(f"{f.name:18}{stamped_on(f, Path(d) / 'release.json.tsr', clock / 'clock.crt') or 'not what was stamped'}")
        else:
            print("no openssl program here")
