"""A complete digital signature scheme, standard library only. One key signs one file."""
import hashlib, secrets


def h(data: bytes) -> bytes:
    return hashlib.sha256(data).digest()


def bits(data: bytes) -> list[int]:
    return [byte >> i & 1 for byte in h(data) for i in range(8)]     # 256 zeros and ones


def make_keys():
    private = [(secrets.token_bytes(32), secrets.token_bytes(32)) for _ in range(256)]
    public = [(h(for_zero), h(for_one)) for for_zero, for_one in private]
    return private, public


def sign(private, file: bytes) -> list[bytes]:
    return [pair[bit] for pair, bit in zip(private, bits(file))]


def verify(public, file: bytes, signature: list[bytes]) -> bool:
    return len(signature) == 256 and all(
        h(secret) == pair[bit] for secret, pair, bit in zip(signature, public, bits(file)))
