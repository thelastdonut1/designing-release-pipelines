"""Open a Windows Installer package and read its tables. Standard library only, any OS.

    python msi_tables.py some.msi                 list the tables and their row counts
    python msi_tables.py some.msi Component ...   print the rows of those tables
    python msi_tables.py some.msi File:FileName,FileSize   ... with only these columns

An .msi is an OLE compound file (a small file system inside one file). Each table is a stream in it,
stored column by column, and every string is a number pointing into one shared string pool.
"""
import struct, sys
from pathlib import Path

FREE = 0xFFFFFFFA                                  # sector numbers from here up are markers


class CompoundFile:
    def __init__(self, data: bytes):
        assert data[:8] == bytes.fromhex("D0CF11E0A1B11AE1"), "not an OLE compound file"
        self.data = data
        self.size, self.mini = 1 << struct.unpack_from("<H", data, 30)[0], 64
        first_dir, _, cutoff, first_mini, _, difat, _ = struct.unpack_from("<7I", data, 48)
        self.cutoff = cutoff
        fat_sectors = [s for s in struct.unpack_from("<109I", data, 76) if s < FREE]
        while difat < FREE:
            block = struct.unpack(f"<{self.size // 4}I", self.sector(difat))
            fat_sectors += [s for s in block[:-1] if s < FREE]
            difat = block[-1]
        self.fat = [n for s in fat_sectors for n in struct.unpack(f"<{self.size // 4}I", self.sector(s))]
        entries = self.chain(first_dir)
        mini = self.chain(first_mini) if first_mini < FREE else b""
        self.minifat = struct.unpack(f"<{len(mini) // 4}I", mini)
        self.streams, self.ministream = {}, b""
        for at in range(0, len(entries), 128):
            entry = entries[at:at + 128]
            kind, length = entry[66], struct.unpack_from("<H", entry, 64)[0]
            start, size = struct.unpack_from("<I", entry, 116)[0], struct.unpack_from("<I", entry, 120)[0]
            if kind == 5:                                            # the root holds the small streams
                self.ministream = self.chain(start)[:size]
            elif kind == 2:
                self.streams[entry[:max(length - 2, 0)].decode("utf-16-le")] = (start, size)

    def sector(self, n: int) -> bytes:
        return self.data[(n + 1) * self.size:(n + 2) * self.size]

    def chain(self, n: int) -> bytes:
        out = []
        while n < FREE:
            out.append(self.sector(n))
            n = self.fat[n]
        return b"".join(out)

    def read(self, name: str) -> bytes:
        start, size = self.streams[name]
        if size >= self.cutoff:
            return self.chain(start)[:size]
        out = []
        while start < FREE:
            out.append(self.ministream[start * self.mini:(start + 1) * self.mini])
            start = self.minifat[start]
        return b"".join(out)[:size]


def plain_name(name: str) -> str:
    """Stream names pack two characters into one. Tables start with U+4840, shown here as '!'."""
    letters = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz._"
    out = ""
    for ch in name:
        c = ord(ch)
        if 0x3800 <= c < 0x4800:
            out += letters[(c - 0x3800) & 63] + letters[(c - 0x3800) >> 6 & 63]
        elif 0x4800 <= c < 0x4840:
            out += letters[c - 0x4800]
        else:
            out += "!" if c == 0x4840 else ch
    return out


class Msi:
    def __init__(self, path):
        self.file = CompoundFile(Path(path).read_bytes())
        self.where = {plain_name(n): n for n in self.file.streams}
        self.load_strings()
        self.tables = {}
        for table, number, column, kind in self.rows_of("_Columns", ["s", "2", "s", "2"]):
            self.tables.setdefault(table, []).append((number, column, kind))
        for columns in self.tables.values():
            columns.sort()

    def load_strings(self):
        pool, data = self.stream("!_StringPool"), self.stream("!_StringData")
        codepage, flags = struct.unpack_from("<HH", pool)
        self.wide = 3 if flags & 0x8000 else 2                       # bytes in one string number
        encoding = {0: "latin-1", 65001: "utf-8"}.get(codepage, f"cp{codepage}")
        self.strings, at, i = [""], 0, 4
        while i < len(pool):
            length, uses = struct.unpack_from("<HH", pool, i)
            i += 4
            if length == 0 and uses:                                 # longer than 64 KB
                length = struct.unpack_from("<I", pool, i)[0]
                i += 4
            self.strings.append(data[at:at + length].decode(encoding, "replace"))
            at += length

    def stream(self, name: str) -> bytes:
        return self.file.read(self.where[name]) if name in self.where else b""

    def rows_of(self, table: str, kinds: list) -> list:
        raw = self.stream("!" + table)
        widths = [self.wide if k == "s" else int(k) for k in kinds]
        count, at, columns = len(raw) // sum(widths), 0, []
        for kind, width in zip(kinds, widths):
            cells = [int.from_bytes(raw[at + r * width:at + (r + 1) * width], "little") for r in range(count)]
            if kind == "s":
                cells = [self.strings[c] for c in cells]
            else:                                                    # integers are stored with an offset
                cells = [c - (1 << (8 * width - 1)) if c else None for c in cells]
            columns.append(cells)
            at += count * width
        return list(zip(*columns))

    def table(self, name: str) -> list:
        """Rows as dictionaries."""
        columns = self.tables[name]
        kinds = ["2" if (k & 0xFFF) == 0x900 else "s" if k & 0x800 else str(k & 0xFF) for _, _, k in columns]
        return [dict(zip([c for _, c, _ in columns], row)) for row in self.rows_of(name, kinds)]


if __name__ == "__main__":
    msi = Msi(sys.argv[1])
    if not sys.argv[2:]:
        for name in sorted(msi.tables):
            print(f"{len(msi.table(name)):5}  {name}")
    for name, _, only in (argument.partition(":") for argument in sys.argv[2:]):
        print(f"[{name}]")
        rows = msi.table(name)
        if "Sequence" in only.split(","):
            rows.sort(key=lambda row: row["Sequence"] or 0)
        for row in rows:
            row = {c: row[c] for c in only.split(",")} if only else row
            print("  " + "  ".join(f"{k}={v}" for k, v in row.items() if v not in (None, "")))
