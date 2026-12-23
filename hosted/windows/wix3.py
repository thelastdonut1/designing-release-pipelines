"""What the packaging tool WiX 3.14.1 does with version numbers that Windows Installer can't hold, and where it puts the
removal of the old version. GitHub's Windows images carry this version of WiX (licence: MS-RL). Nothing of it is copied here."""
import os, subprocess
from pathlib import Path
import msi
from larkspur import FAMILY, LAB, compile_program

SOURCE = """<Wix xmlns="http://schemas.microsoft.com/wix/2006/wi">
  <Product Id="*" Name="Larkspur" Version="@VERSION@" Manufacturer="Nobody" Language="1033" UpgradeCode="@FAMILY@">
    <Package InstallerVersion="200" Compressed="yes" />
    <MajorUpgrade DowngradeErrorMessage="A newer version is already installed." />
    <MediaTemplate EmbedCab="yes" />
    <Directory Id="TARGETDIR" Name="SourceDir"><Directory Id="ProgramFilesFolder"><Directory Id="INSTALLDIR" Name="Larkspur" /></Directory></Directory>
    <Feature Id="Everything"><Component Directory="INSTALLDIR"><File Source="@PROGRAM@" /></Component></Feature>
  </Product>
</Wix>"""
tools, folder = Path(os.environ["WIX"], "bin"), LAB / "wix3"
folder.mkdir(parents=True, exist_ok=True)
for version in ("2.4.1", "26.12.1", "2026.12.1", "2.4.65536", "2.4.1.7"):
    package = folder / "larkspur.msi"
    package.unlink(missing_ok=True)
    (folder / "larkspur.wxs").write_text(SOURCE.replace("@VERSION@", version).replace("@FAMILY@", FAMILY).replace("@PROGRAM@", str(compile_program("2.4.1"))))
    print(f"\nversion {version}")
    for command in (["candle.exe", "-nologo", "larkspur.wxs"], ["light.exe", "-nologo", "-sval", "larkspur.wixobj", "-o", "larkspur.msi"]):
        done = subprocess.run([tools / command[0], *command[1:]], cwd=folder, capture_output=True, text=True)
        said = [line.split(" : ", 1)[-1] for line in (done.stdout + done.stderr).splitlines() if "error" in line or "warning" in line]
        print(f"   {command[0]:11} exit code {done.returncode}", *said, sep="\n      " if said else " ")
        if done.returncode:
            break
    if package.exists():
        order = {a: msi.read_value(package, f"SELECT `Sequence` FROM `InstallExecuteSequence` WHERE `Action` = '{a}'")
                 for a in ("InstallValidate", "RemoveExistingProducts", "InstallInitialize")}
        print("   order:", order, "| ProductVersion:", msi.read_value(package, "SELECT `Value` FROM `Property` WHERE `Property` = 'ProductVersion'"))
