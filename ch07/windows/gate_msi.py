"""Put .msi packages through the installer gate, on a machine that has nothing but Windows.

    python gate_msi.py build       makes the packages. Needs the C compiler of Visual Studio on the PATH
    python gate_msi.py try         runs the gate on each of them. Needs an administrator, on a machine that you can lose
    python gate_msi.py runtimes    which parts of Microsoft's C runtime this machine has already

A container will do for "try", because these programs have no window to show. On GitHub's windows-2022 machines the image is
there already. In PowerShell, from the folder that holds gate.py:

    $python = Split-Path (Get-Command python).Source
    docker run --rm -v C:\\larkspur-lab:C:\\larkspur-lab -v "${python}:C:\\python:ro" -v "${PWD}:C:\\work:ro" `
        mcr.microsoft.com/windows/servercore:ltsc2022 C:\\python\\python.exe -B C:\\work\\windows\\gate_msi.py try
"""
import hashlib, json, os, subprocess, sys, time
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
from gate import contents, gate, registry, run

LAB = Path(r"C:\larkspur-lab")
LIST = LAB / "gate.json"
OURS, PROGRAM = "Program Files/Larkspur/", r"C:\Program Files\Larkspur\larkspur.exe"


def build():
    """Nine packages, each with the list that its build would have recorded."""
    from larkspur import compile_program, package
    source = LAB / "native"
    source.mkdir(parents=True, exist_ok=True)
    (source / "larkspur.c").write_text('#include <stdio.h>\nint main(void) { puts("larkspur 2.4.1"); return 0; }\n')
    for option in ("MD", "MT"):                              # with the C runtime in a library of its own, and linked in
        subprocess.run(["cl", "/nologo", f"/{option}", "/O2", f"/Felarkspur-{option}.exe", "larkspur.c"], cwd=source, check=True,
                       stdout=subprocess.DEVNULL)
    needs_runtime = source / "larkspur-MD.exe"
    good, old = compile_program("2.4.1"), compile_program("2.4.0")
    helper = r'reg.exe add HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Run /v Larkspur /d "larkspur.exe --sync" /f'
    made = {}
    for name, version, promised, packed, options in (
            ("the release", "2.4.1", good, good, {}),
            ("packed from a working folder", "2.4.1", good, good, {"more_files": {".env": "UPLOAD_TOKEN=not-a-real-one\n", "larkspur.pdb": "symbols\n"}}),
            ("a library that only we have", "2.4.1", needs_runtime, needs_runtime, {"numbers": "2.4.1.0"}),
            ("yesterday's files", "2.4.1", good, old, {"numbers": "2.4.1.0"}),
            ("a script that nobody undid", "2.4.1", good, good, {"actions": [("Helper", 3106, helper, 6000, "NOT REMOVE")]}),
            ("2.4.0", "2.4.0", old, old, {}),
            ("candidate", "2.5.0-rc.1", compile_program("2.5.0-rc.1"), compile_program("2.5.0-rc.1"), {}),
            ("final", "2.5.0", compile_program("2.5.0"), compile_program("2.5.0"), {})):
        file = package(version, program=packed, **options)
        number = version.split("-")[0]                       # a candidate and the final release share these three numbers
        expected = {OURS + "larkspur.exe": hashlib.sha256(promised.read_bytes()).hexdigest(),
                    **{OURS + n: hashlib.sha256((file.parent / n).read_bytes()).hexdigest() for n in ("help.txt", "settings.ini")},
                    f"[installed, HKLM] Larkspur {number}": None, "[PATH, HKLM] C:\\Program Files\\Larkspur\\": None,
                    r"[HKLM] SOFTWARE\Larkspur": None}
        made[name] = str(file), expected, number
    LIST.write_text(json.dumps(made, indent=1))
    print("built", len(made), "packages")


def silently(how: str, file: str) -> list:
    return ["msiexec", how, file, "/quiet", "/norestart"]


def try_packages():
    packages = json.loads(LIST.read_text())
    began = time.monotonic()
    before = contents()
    print(f"{len(before):,} files and entries on this machine, listed in {time.monotonic() - began:.0f} s")
    time.sleep(20)
    after = contents()
    print("changed in the 20 seconds after that, although we did nothing:", [p for p in {**before, **after} if before.get(p) != after.get(p)] or "nothing")
    for title, name, earlier in (("the release", "the release", ()), ("packed from a working folder",) * 2 + ((),),
                                 ("a library that only we have",) * 2 + ((),), ("yesterday's files",) * 2 + ((),),
                                 ("a script that nobody undid",) * 2 + ((),), ("the release, over 2.4.0", "the release", ("2.4.0",)),
                                 ("the release, installed twice", "the release", ("the release",)),
                                 ("final 2.5.0", "final", ()), ("final 2.5.0, over 2.5.0-rc.1", "final", ("candidate",))):
        file, expected, version = packages[name]
        problems = gate(expected, version, install=[silently("/i", packages[old][0]) for old in earlier] + [silently("/i", file)],
                        start=[PROGRAM], remove=silently("/x", file))
        print(f"{title:31}" + f"\n{'':31}".join(p.replace(OURS, "") for p in problems or ["nothing to report"]), flush=True)
        for old in earlier:                                  # what is left belongs to this experiment, not to the next one
            subprocess.run(silently("/x", packages[old][0]))
        subprocess.run(["reg", "delete", r"HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Run", "/v", "Larkspur", "/f"], capture_output=True)


def runtimes():
    """Which parts of Microsoft's C and C++ runtime are already here, and does a program that needs them start?"""
    system = Path(os.environ["SystemRoot"], "System32")
    print("C runtime libraries in System32:", ", ".join(sorted(p.name for p in system.glob("*140*.dll"))) or "none",
          "| ucrtbase.dll:", (system / "ucrtbase.dll").exists())
    installed = [name for name in registry() if name.startswith("[installed")]
    print("records in the list of programs:", len(installed), "| with Visual C++ in the name:", sum("Visual C++" in name for name in installed))
    for option, meaning in (("MD", "needs VCRUNTIME140.dll"), ("MT", "has it linked in")):
        print(f"a program that {meaning}:", run([LAB / "native" / f"larkspur-{option}.exe"]))


if __name__ == "__main__":
    for command in sys.argv[1:] or ["try"]:
        {"build": build, "try": try_packages, "runtimes": runtimes}[command]()
        sys.stdout.flush()
