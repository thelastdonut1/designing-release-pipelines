"""What can somebody see of an installer's contents without running it?   python looking.py folder-with-innounp

An Inno Setup installer around a program that PyInstaller has bundled, and the same with NSIS, opened with 7-Zip, innoextract and innounp.
"""
import re, shutil, subprocess, sys, tempfile
from pathlib import Path
import inno, nsis
from larkspur import LAB, build
from try_pyinstaller import listing, pyinstaller

LAB.mkdir(exist_ok=True)
unpacker = Path(sys.argv[1]).resolve() / "innounp.exe"
bundle = pyinstaller(Path(tempfile.gettempdir(), "larkspur-looking"), "folder")
packed = {"larkspur.exe": bundle / "larkspur.exe", "python312.dll": next(bundle.rglob("python312.dll")), "_webp.pyd": next(bundle.rglob("_webp*.pyd")),
          "help.txt": build("2.4.1")["help.txt"]}
made = {"Inno Setup": inno.setup("2.4.1", packed, directives={"Compression": "lzma2/max", "SolidCompression": "yes"}), "NSIS": nsis.setup("2.4.1", packed)}
WORDS = ("larkspur.exe", "python312.dll", "_webp.pyd", "help.txt")


def ask(*command):
    program = shutil.which(str(command[0]))
    if not program:
        return None, "not installed"
    done = subprocess.run([program, *map(str, command[1:])], capture_output=True, text=True, errors="replace", timeout=120)
    return done.returncode, done.stdout + done.stderr


for tool, installer in made.items():
    print(f"\n## {tool}: {installer.name}, {installer.stat().st_size:,} bytes")
    content = installer.read_bytes()
    print("names that stand in the file as plain text:", [w for w in WORDS if w.encode() in content or w.encode("utf-16-le") in content] or "none")
    for command in (["7z", "l", installer], ["innoextract", "--list", installer], [unpacker, "-v", installer]):
        code, text = ask(*command)
        name = Path(command[0]).stem
        print(f"{name}: exit code {code}, sees {[w for w in WORDS if w in text] or 'none of our files'}")
        for line in [x for x in text.splitlines() if re.search(r"^Type =|rror|arning|not support|Setup version|;Version|" + "|".join(WORDS), x)][:9]:
            print("       ", line.strip()[:150])

out = LAB / "unpacked"
code, text = ask(unpacker, "-x", "-b", "-y", f"-d{out}", made["Inno Setup"])
print("\ninnounp -x: exit code", code)
for name, path in listing(out).items():
    same = [n for n, p in packed.items() if p.read_bytes() == path.read_bytes()]
    print(f"    {name}  {path.stat().st_size:,} bytes{'  (the same bytes as we packed)' if same else ''}")
program = next(out.rglob("larkspur.exe"))
print("\npython inside_pyinstaller.py on the program that came out of the installer:")
print(subprocess.run([sys.executable, "inside_pyinstaller.py", program], capture_output=True, text=True).stdout)
print("the installer was never started, and there is no program folder:", not Path(r"C:\Program Files\Larkspur").exists())
