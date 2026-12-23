"""Have a timestamp authority stamp a file (say, the signature of a release's list), and check the stamp.

    python stamp_list.py          # needs the openssl program; everything runs on this machine

The authority here is one we make up on the spot, with a key of its own. A real one is a web server that takes the same
request (RFC 3161), and its certificate is one that your customers' machines already trust.
"""
import subprocess, tempfile
from pathlib import Path

work = Path(tempfile.mkdtemp())
(work / "tsa.cnf").write_text("""
[tsa]
default_tsa = here
[here]
serial = serial
default_policy = 1.2.3.4
digests = sha256
signer_digest = sha256
accuracy = secs:1
""")


def openssl(*arguments) -> subprocess.CompletedProcess:
    return subprocess.run(["openssl", *arguments], cwd=work, capture_output=True, text=True)


def verdict(file: str) -> str:
    done = openssl("ts", "-verify", "-data", file, "-in", "answer.tsr", "-CAfile", "clock.crt")
    return "accepted" if done.returncode == 0 else "refused"


(work / "SHA256SUMS.minisig2").write_bytes(b"the signature of the list for 2.4.1")
(work / "other").write_bytes(b"a signature made later")
openssl("req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "30", "-subj", "/CN=somebody else's clock", "-keyout",
        "clock.key", "-out", "clock.crt", "-addext", "extendedKeyUsage=critical,timeStamping").check_returncode()
openssl("ts", "-query", "-data", "SHA256SUMS.minisig2", "-sha256", "-cert", "-out", "question.tsq").check_returncode()
openssl("ts", "-reply", "-config", "tsa.cnf", "-queryfile", "question.tsq", "-signer", "clock.crt", "-inkey", "clock.key",
        "-out", "answer.tsr").check_returncode()
stamp = openssl("ts", "-reply", "-in", "answer.tsr", "-text").stdout
print("question:", (work / "question.tsq").stat().st_size, "bytes, answer:", (work / "answer.tsr").stat().st_size, "bytes")
print(next(line for line in stamp.splitlines() if line.startswith("Time stamp:")))
print("the stamped signature    ", verdict("SHA256SUMS.minisig2"))
print("another file, same stamp ", verdict("other"))
