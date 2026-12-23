"""Five of the 256 pairs in a one-time signature, with real numbers, and what a forger can copy from them.

Every value is cut to its first eight hex digits. The keys are random, so each run prints others.
"""
from one_time import bits, h, make_keys, sign, verify

private, public = make_keys()
installer = b"larkspur-2.4.1-setup.exe, the real one"
evil = b"larkspur-2.4.1-setup.exe, with a surprise inside"
signature = sign(private, installer)
assert verify(public, installer, signature) and not verify(public, evil, signature)


def short(value: bytes) -> str:
    return value.hex()[:8]


print("      public key            the real installer          another file")
print("pair  for a 0   for a 1     bit  secret    its hash     bit  secret")
for pair in range(5, 10):
    revealed, ours, theirs = signature[pair - 1], bits(installer)[pair - 1], bits(evil)[pair - 1]
    print(f"{pair:<6}{short(public[pair - 1][0])}  {short(public[pair - 1][1])}    {ours}    "
          f"{short(revealed)}  {short(h(revealed))}     {theirs}    "
          f"{short(revealed) if theirs == ours else 'never revealed'}")
