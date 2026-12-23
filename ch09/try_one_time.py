"""Use the scheme, attack it, then swap the key as well."""
import one_time
from one_time import bits, h, make_keys, sign, verify

private, public = make_keys()
installer = b"larkspur-2.4.1-setup.exe, the real one"
evil = b"larkspur-2.4.1-setup.exe, with a surprise inside"
signature = sign(private, installer)

print("the real installer           ", verify(public, installer, signature))
print("one byte changed             ", verify(public, installer.replace(b"r", b"R", 1), signature))
print("other file, same signature   ", verify(public, evil, signature))
print()
print("sizes in bytes: private key", 256 * 2 * 32, "public key", 256 * 2 * 32, "signature", 256 * 32)
need = sum(a != b for a, b in zip(bits(installer), bits(evil)))
print("secrets a forger is missing for the other file:", need, "of 256")
print()

# The attacker brings a key pair of their own and replaces all three things on the server.
their_private, their_public = make_keys()
server = {"setup.exe": evil, "setup.exe.sig": sign(their_private, evil), "public.key": their_public}
print("file and signature swapped   ", verify(public, server["setup.exe"], server["setup.exe.sig"]))
print("public key swapped as well   ", verify(server["public.key"], server["setup.exe"], server["setup.exe.sig"]))
print()


def careless_verify(public, file, signature):
    return all(h(secret) == pair[bit] for secret, pair, bit in zip(signature, public, bits(file)))


print("no length check, no signature", careless_verify(public, evil, []))
