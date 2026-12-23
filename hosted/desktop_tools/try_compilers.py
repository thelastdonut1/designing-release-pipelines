"""A tiny C program with Microsoft's compiler and a tiny .NET program, each built twice: the same bytes? And if not, which ones differ?

    python try_compilers.py
"""
import os, platform, shutil, stat, subprocess, sys, time
from pathlib import Path
from where_they_differ import differences

LAB = Path(r"C:\larkspur-lab\compilers")
C = "#include <stdio.h>\n#include <assert.h>\nint main(int n, char **v) { (void)v; assert(n < 9); printf(\"larkspur 2.4.1\\n\"); return 0; }\n"
CSHARP = "System.Diagnostics.Debug.Assert(args.Length < 9);\nSystem.Console.WriteLine(\"larkspur 2.4.1\");\n"
PROJECT = """<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup>
    <OutputType>Exe</OutputType>
    <TargetFramework>net10.0</TargetFramework>
    <Version>2.4.1</Version>
  </PropertyGroup>
</Project>
"""


def run(command, cwd, **env):
    done = subprocess.run(command, cwd=cwd, env={**os.environ, **env}, capture_output=True, text=True, errors="replace")
    if done.returncode:
        raise RuntimeError((done.stdout + done.stderr)[-1500:])
    return done.stdout + done.stderr


def compiler_setup() -> str:
    """The batch file that puts Microsoft's compiler on the PATH."""
    where = Path(os.environ["ProgramFiles(x86)"], r"Microsoft Visual Studio\Installer\vswhere.exe")
    home = subprocess.run([where, "-latest", "-products", "*", "-property", "installationPath"], capture_output=True, text=True).stdout.strip()
    return str(Path(home, r"VC\Auxiliary\Build\vcvars64.bat"))


VCVARS = compiler_setup()


def remove(folder: Path):
    """Git writes its files read-only, and Windows doesn't delete those."""
    for path in folder.rglob("*"):
        if path.is_file():
            path.chmod(stat.S_IWRITE)
    shutil.rmtree(folder, ignore_errors=True)


def cl(options: str, linker: str = ""):
    def build(folder: Path) -> list:
        (folder / "larkspur.c").write_text(C)
        script = folder / "build.cmd"
        script.write_text(f'@call "{VCVARS}" >nul\n@cl /nologo {options} larkspur.c {("/link " + linker) if linker else ""}\n')
        run(["cmd", "/c", str(script)], folder)
        return [folder / name for name in ("larkspur.exe", "larkspur.obj", "larkspur.pdb") if (folder / name).exists()]
    return build


def dotnet(*options, git=False):
    def build(folder: Path) -> list:
        (folder / "larkspur.csproj").write_text(PROJECT), (folder / "Program.cs").write_text(CSHARP)
        if git:
            when = {"GIT_AUTHOR_DATE": "1700000000 +0000", "GIT_COMMITTER_DATE": "1700000000 +0000"}
            (folder / ".gitignore").write_text("bin/\nobj/\n")
            for words in (["init", "--quiet"], ["add", "."], ["-c", "user.name=ana", "-c", "user.email=ana@example.com", "commit", "--quiet", "-m", "2.4.1"]):
                run(["git", *words], folder, **when)
        run(["dotnet", "build", "--configuration", "Release", "--nologo", "--disable-build-servers", *options], folder)
        made = folder / "bin" / "Release" / "net10.0"
        return [made / name for name in ("larkspur.dll", "larkspur.exe", "larkspur.pdb")]
    return build


CI = "-p:ContinuousIntegrationBuild=true"
CASES = [("cl /O2", cl("/O2"), ("ana", "ben")),
         ("cl /O2 /Brepro, link /Brepro", cl("/O2 /Brepro", "/Brepro"), ("ana", "ben")),
         ("cl /O2 /Brepro, and nothing for the linker", cl("/O2 /Brepro"), ("ana", "ben")),
         ("cl /O2, link /Brepro", cl("/O2", "/Brepro"), ("ana", "ben")),
         ("cl /O2 /Zi", cl("/O2 /Zi", "/DEBUG"), ("ana", "ben")),
         ("cl /O2 /Zi, link /Brepro, one folder", cl("/O2 /Zi /Brepro", "/DEBUG /Brepro"), ("ana", "ana")),
         ("cl /O2 /Zi, link /Brepro, two folders", cl("/O2 /Zi /Brepro", "/DEBUG /Brepro"), ("ana", "ben")),
         ("the same with /PDBALTPATH:larkspur.pdb", cl("/O2 /Zi /Brepro", "/DEBUG /Brepro /PDBALTPATH:larkspur.pdb"), ("ana", "ben")),
         ("dotnet build, one folder", dotnet(), ("ana", "ana")),
         ("dotnet build, two folders", dotnet(), ("ana", "ben")),
         ("dotnet build, two folders, two copies of one commit", dotnet(git=True), ("ana", "ben")),
         ("the same with ContinuousIntegrationBuild", dotnet(CI, git=True), ("ana", "ben")),
         ("ContinuousIntegrationBuild without a repository", dotnet(CI), ("ana", "ben")),
         ("dotnet build with Deterministic=false, one folder", dotnet("-p:Deterministic=false"), ("ana", "ana"))]

if __name__ == "__main__":
    print(platform.platform())
    for command in ("cl", "link"):
        (LAB).mkdir(parents=True, exist_ok=True)
        (LAB / "version.cmd").write_text(f'@call "{VCVARS}" >nul\n@{command} 2>&1\n@exit /b 0\n')
        print([line for line in run(["cmd", "/c", str(LAB / "version.cmd")], LAB).splitlines() if "Version" in line][:1])
    print("dotnet", run(["dotnet", "--version"], LAB).strip())
    for label, build, people in CASES:
        try:
            made = []
            for person in people:
                folder = LAB / person / "larkspur"
                remove(folder)
                folder.mkdir(parents=True)
                made.append({path.name: path.read_bytes() for path in build(folder)})
                time.sleep(2.1)
            print(f"\n{label}")
            for name in made[0]:
                a, b = made[0][name], made[1][name]
                if a == b:
                    print(f"    {name:14} same")
                else:
                    print(f"    {name:14} different: " + "; ".join(f"{number} bytes {what}" for what, number in differences(a, b).items()))
        except RuntimeError as error:
            print(f"\n{label}\n    no result: {error}")
        sys.stdout.flush()
