import hashlib
from pathlib import Path

installer, checksum = Path("setup.exe"), Path("setup.exe.sha256")


def publish(content: bytes) -> None:
    installer.write_bytes(content)
    checksum.write_text(hashlib.sha256(content).hexdigest())


def customer_checks() -> str:
    match = hashlib.sha256(installer.read_bytes()).hexdigest() == checksum.read_text()
    return "OK, checksum matches" if match else "BAD, checksum does not match"


publish(b"the real installer")
print("as published              ", customer_checks())
installer.write_bytes(b"something else entirely")
print("installer swapped         ", customer_checks())
publish(b"something else entirely")
print("installer and hash swapped", customer_checks())
