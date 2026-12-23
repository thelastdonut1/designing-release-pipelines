"""Write the file from which PyInstaller makes the version record of a Windows program.

    python version_file.py version_info.txt 2.4.1 1841 3f0fbacbbf3fd2021faf5fcbd47cdc59b250d62e
    pyinstaller --version-file version_info.txt larkspur.py

The arguments are the file to write, the version, the build number and the commit. PyInstaller cuts a fourth number
above 65,535 down to 16 bits without saying so, so this program refuses it.
"""
import sys
from pathlib import Path

RECORD = """\
VSVersionInfo(
  ffi=FixedFileInfo(filevers=({numbers}), prodvers=({numbers})),
  kids=[
    StringFileInfo([StringTable("040904B0", [
      StringStruct("ProductName", "Larkspur"),
      StringStruct("FileDescription", "Larkspur"),
      StringStruct("FileVersion", "{version} (build {build})"),
      StringStruct("ProductVersion", "{version}"),
      StringStruct("Comments", "commit {commit}")])]),
    VarFileInfo([VarStruct("Translation", [0x409, 1200])])])
"""


def version_file(version: str, build: str, commit: str) -> str:
    numbers = [int(part) for part in version.partition("-")[0].split(".")] + [int(build)]
    if len(numbers) != 4 or max(numbers) > 65535:
        raise ValueError(f"{version}, build {build}: Windows wants four numbers up to 65535")
    return RECORD.format(numbers=", ".join(map(str, numbers)), version=version, build=build, commit=commit)


if __name__ == "__main__":
    if len(sys.argv) != 5:
        sys.exit(__doc__)
    Path(sys.argv[1]).write_text(version_file(*sys.argv[2:]), encoding="utf-8")
