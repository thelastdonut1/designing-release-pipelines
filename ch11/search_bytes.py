"""Look for libwebp in the bytes of a release, not in its file names.

    python search_bytes.py archive/larkspur-2.2.1-rc1-win-x64.zip        (or the folder of an installed copy)

A word in a file is only a mention. The table is proof: these are the sizes of the
tables at the heart of CVE-2023-4863 (kTableSize in libwebp's src/dec/vp8l_dec.c),
and a file that holds all twelve in a row holds the decoder. The fixed versions have
the table too, so it shows the decoder and not the flaw. Standard library only.
"""
import struct, sys

from look_inside import files_of

SIZES = [2300 + n for n in (654, 656, 658, 662, 670, 686, 718, 782, 912, 1168, 1680, 2704)]
TABLES = [struct.pack(f"<12{size}", *SIZES) for size in "HI"]    # 32 bits each up to 0.6.0


def is_compiled(name):
    return name.lower().endswith((".pyd", ".dll", ".exe", ".so", ".dylib")) or ".so." in name


def compiled_files(archive):
    for name, read in files_of(archive):
        if is_compiled(name):
            yield name, read()


def mentions(word, name, data):
    return word.lower().encode() in name.lower().encode() + data.lower()


def compiled_with(archive, word):
    """Compiled files that carry the word in their name or in their bytes."""
    return [name for name, data in compiled_files(archive) if mentions(word, name, data)]


if __name__ == "__main__":
    searched = 0
    for searched, (name, data) in enumerate(compiled_files(sys.argv[1]), 1):
        if any(table in data for table in TABLES):
            print(f"{name}  has the decoder")
        elif mentions("webp", name, data):
            print(f"{name}  only mentions webp")
    print("searched", searched, "compiled files")
