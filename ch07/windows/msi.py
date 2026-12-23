"""Write a Windows Installer package without a packaging tool.

An .msi file is a database. This writes its tables with SQL through msi.dll, the library that Windows Installer itself
uses, and packs the files with makecab. Both come with Windows, so there is nothing to install and nothing to license,
and every row that the engine will act on is visible in the calling program. Runs only on Windows.
"""
import ctypes, subprocess, tempfile, uuid
from pathlib import Path

# Column types as Microsoft's documentation writes them: s is text, l is text that can be translated, i2 and i4 are
# integers. A small letter means that the column must have a value. A star marks the primary key.
TABLES = """
Property                *Property:s72 Value:l0
Directory               *Directory:s72 Directory_Parent:S72 DefaultDir:l255
Component               *Component:s72 ComponentId:S38 Directory_:s72 Attributes:i2 Condition:S255 KeyPath:S72
Feature                 *Feature:s38 Feature_Parent:S38 Title:L64 Description:L255 Display:I2 Level:i2 Directory_:S72 Attributes:i2
FeatureComponents       *Feature_:s38 *Component_:s72
File                    *File:s72 Component_:s72 FileName:l255 FileSize:i4 Version:S72 Language:S20 Attributes:I2 Sequence:i2
Media                   *DiskId:i2 LastSequence:i2 DiskPrompt:L64 Cabinet:S255 VolumeLabel:S32 Source:S72
Registry                *Registry:s72 Root:i2 Key:l255 Name:L255 Value:L0 Component_:s72
Environment             *Environment:s72 Name:l255 Value:L255 Component_:s72
Upgrade                 *UpgradeCode:s38 *VersionMin:S20 *VersionMax:S20 *Language:S255 *Attributes:i4 Remove:S255 ActionProperty:s72
LaunchCondition         *Condition:s255 Description:l255
CustomAction            *Action:s72 Type:i2 Source:S72 Target:S255
InstallExecuteSequence  *Action:s72 Condition:S255 Sequence:I2
"""

library = ctypes.WinDLL("msi")
library.MsiCreateRecord.restype = ctypes.c_uint32


def call(function: str, *arguments):
    code = getattr(library, function)(*arguments)
    if code:
        raise OSError(f"{function} returned {code} for {arguments}")


def opened(function: str, *arguments) -> int:
    """Call a function whose last parameter receives a handle, and return the handle."""
    handle = ctypes.c_uint32()
    call(function, *arguments, ctypes.byref(handle))
    return handle.value


def new_guid() -> str:
    return "{" + str(uuid.uuid4()).upper() + "}"


def sql(database: int, statement: str, *values):
    """Run one statement. Each ? takes a value: text, a whole number, None, or a Path, which stores the file's bytes."""
    record = library.MsiCreateRecord(len(values))
    for n, value in enumerate(values, 1):
        if isinstance(value, Path):
            call("MsiRecordSetStreamW", record, n, str(value))
        elif isinstance(value, int):
            call("MsiRecordSetInteger", record, n, value)
        elif value is not None:
            call("MsiRecordSetStringW", record, n, value)
    view = opened("MsiDatabaseOpenViewW", database, statement)
    call("MsiViewExecute", view, record)
    call("MsiViewClose", view)
    library.MsiCloseHandle(view)
    library.MsiCloseHandle(record)


def columns(line: str) -> tuple[str, list, str]:
    """Turn one line of TABLES into a table name, its columns, and the statement that creates it."""
    table, *fields = line.split()
    names, keys, types = [], [], []
    for field in fields:
        name, kind = field.lstrip("*").split(":")
        letter, size = kind[0], int(kind[1:])
        sort = ({2: "SHORT", 4: "LONG"}[size] if letter in "iI" else f"CHAR({size})" if size else "LONGCHAR")
        names.append(name)
        keys += [f"`{name}`"] if field[0] == "*" else []
        types.append(f"`{name}` {sort}" + (" NOT NULL" if letter.islower() else "") + (" LOCALIZABLE" if letter in "lL" else ""))
    return table, names, f"CREATE TABLE `{table}` ({', '.join(types)} PRIMARY KEY {', '.join(keys)})"


def write_package(target: Path, rows: dict, files: dict, template: str = "x64;1033") -> Path:
    """rows is {table: [row, ...]}. files is {key in the File table: Path}, in the order of their Sequence numbers."""
    target.parent.mkdir(parents=True, exist_ok=True)
    target.unlink(missing_ok=True)
    database = opened("MsiOpenDatabaseW", str(target), ctypes.c_void_p(3))                  # 3 means: make a new one
    for line in TABLES.strip().splitlines():
        table, names, statement = columns(line)
        sql(database, statement)
        for row in rows.get(table, []):
            sql(database, f"INSERT INTO `{table}` ({', '.join(f'`{n}`' for n in names)}) VALUES ({', '.join('?' * len(names))})", *row)
    with tempfile.TemporaryDirectory() as folder:
        lines = [".Set CabinetNameTemplate=files.cab", ".Set DiskDirectoryTemplate=.", ".Set Cabinet=on", ".Set Compress=on",
                 ".Set RptFileName=nul", ".Set InfFileName=nul", *(f'"{path}" {key}' for key, path in files.items())]
        Path(folder, "pack.ddf").write_text("\n".join(lines))
        subprocess.run(["makecab", "/f", "pack.ddf"], cwd=folder, check=True, stdout=subprocess.DEVNULL)
        sql(database, "INSERT INTO `_Streams` (`Name`, `Data`) VALUES (?, ?)", "files.cab", Path(folder, "files.cab"))
        summary = opened("MsiGetSummaryInformationW", database, None, 12)
        number, text = 3, 30
        for key, kind, value in ((2, text, "Installation Database"), (3, text, "A made-up product"), (4, text, "Nobody"),
                                 (7, text, template), (9, text, new_guid()),                # 9: the package code
                                 (14, number, 200), (15, number, 2), (19, number, 2)):       # 15: compressed, long names
            call("MsiSummaryInfoSetPropertyW", summary, key, kind, value if kind == number else 0, None,
                 value if kind == text else None)
        call("MsiSummaryInfoPersist", summary)
        library.MsiCloseHandle(summary)
        call("MsiDatabaseCommit", database)
        library.MsiCloseHandle(database)
    return target


def read_value(package_file: Path, statement: str) -> str:
    """Run a SELECT on a finished package and return the first column of the first row, or ""."""
    database = opened("MsiOpenDatabaseW", str(package_file), None)                           # None means: only read
    view = opened("MsiDatabaseOpenViewW", database, statement)
    call("MsiViewExecute", view, 0)
    record, text, size = ctypes.c_uint32(), ctypes.create_unicode_buffer(4096), ctypes.c_uint32(4096)
    if library.MsiViewFetch(view, ctypes.byref(record)) == 0:                                # 259 means: no more rows
        call("MsiRecordGetStringW", record, 1, text, ctypes.byref(size))
    for handle in (record, view, database):
        library.MsiCloseHandle(handle)
    return text.value
