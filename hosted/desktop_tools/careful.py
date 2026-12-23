"""The two scripts larkspur.iss and larkspur.nsi, with the same handles for the tests as inno.py and nsis.py."""
import itertools, os, shutil, subprocess
from pathlib import Path
import inno, larkspur, nsis
from larkspur import HOME, LAB, build, files_there, powershell

HERE = Path(__file__).parent
serial = itertools.count(1)


def staged(version: str, files: dict) -> Path:
    """The files of one version in a folder, as a build would leave them."""
    folder = LAB / "careful" / f"{os.getpid()}-{next(serial):03}-{version}"
    folder.mkdir(parents=True)
    for name, path in files.items():
        shutil.copy2(path, folder / name)
    return folder


def compiled(command: list, made: Path) -> Path:
    done = subprocess.run([str(word) for word in command], capture_output=True, text=True, errors="replace")
    if done.returncode:
        raise SystemExit(done.stdout + done.stderr)
    return made


class Beside:
    """Inno Setup, a folder for each version."""
    COMPILER, SILENT = inno.COMPILER, inno.SILENT
    log_of = staticmethod(inno.log_of)
    silently = staticmethod(inno.silently)

    @staticmethod
    def setup(version, files=None, more="", **_):
        built = staged(version, files or build(version))
        out, script = built.with_name(built.name + "-setup"), built.with_name(built.name + ".iss")
        script.write_text((HERE / "larkspur.iss").read_text() + more)
        return compiled([inno.COMPILER, "/Q", f"/DVersion={version}", f"/DBuilt={built}", f"/O{out}", script], out / f"larkspur-{version}-setup.exe")

    @staticmethod
    def current():
        """The folder that the shortcut leads to."""
        links = [menu / "Larkspur.lnk" for menu in larkspur.MENUS.values() if (menu / "Larkspur.lnk").exists()]
        return Path(powershell(f"(New-Object -ComObject WScript.Shell).CreateShortcut('{links[0]}').TargetPath")).parent if links else None

    @classmethod
    def machine(cls):
        folder = cls.current()
        return f"shortcut to {folder.name}: {larkspur.machine(folder, extras=False)}" if folder else f"no shortcut | record {', '.join(v for *_, v in larkspur.records()) or 'none'}"

    @classmethod
    def left_over(cls):
        folder = cls.current()
        others = {name.split("/")[0] for name in files_there() if "/" in name} - {folder.name if folder else ""}
        waiting = [menu / "Larkspur.new.lnk" for menu in larkspur.MENUS.values()]
        return ([f"folder {name}" for name in sorted(others)] + [name for name in files_there() if name.endswith(".tmp") and "/" not in name]
                + [link.name for link in waiting if link.exists()])

    @classmethod
    def says(cls):
        folder = cls.current()
        return larkspur.says(folder / "larkspur.exe") if folder else "no shortcut"


class Swap:
    """NSIS, two renames."""
    COMPILER, SILENT = nsis.COMPILER, nsis.SILENT
    log_of = staticmethod(nsis.log_of)
    silently = staticmethod(nsis.silently)

    @staticmethod
    def setup(version, files=None, **_):
        built = staged(version, files or build(version))
        made = compiled([nsis.COMPILER, "/V2", f"/DVERSION={version}", f"/DBUILT={built}", HERE / "larkspur.nsi"], HERE / f"larkspur-{version}-setup.exe")
        out = built.with_name(built.name + "-setup")
        out.mkdir()
        return Path(shutil.move(made, out / made.name))

    machine = staticmethod(larkspur.machine)
    says = staticmethod(larkspur.says)

    @staticmethod
    def left_over():
        waiting = [menu / "Larkspur.new.lnk" for menu in larkspur.MENUS.values()]
        return ([f"folder {name}" for name in ("Larkspur.setup-new", "Larkspur.setup-ready", "Larkspur.setup-old") if HOME.with_name(name).exists()]
                + [link.name for link in waiting if link.exists()])
