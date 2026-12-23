"""The two careful scripts, larkspur.iss and larkspur.nsi: do they do what their comments say?   python try_careful.py Beside|Swap"""
import shutil, subprocess, sys, threading, time
import careful
from answers import check, look, surprises, title
from larkspur import HOME, LAB, MENUS, clean, files_there, records, shortcuts, version_record
from processes import Locked, Running, run

LAB.mkdir(exist_ok=True)
tool = getattr(careful, sys.argv[1])
beside = tool is careful.Beside
p240, p241, p242 = (tool.setup(version) for version in ("2.4.0", "2.4.1", "2.4.2"))
START = {version: f"larkspur {version} with engine {version}" for version in ("2.4.0", "2.4.1", "2.4.2")}


def install(package, more=""):
    return run(tool.silently(package, more), 60)


def fresh(package=p240):
    clean()
    code = install(package)
    assert code == 0, code


title(f"{sys.argv[1]}: ordinary use")
clean()
check("a first installation", (0, START["2.4.0"], "2.4.0"), (install(p240), tool.says(), records()[0][2]))
look("machine", tool.machine())
check("an upgrade", (0, START["2.4.1"], "2.4.1", []), (install(p241), tool.says(), records()[0][2], tool.left_over()))
look("machine", tool.machine())
look("in the folder", files_there())
check("the next one", (0, START["2.4.2"], "2.4.2", []), (install(p242), tool.says(), records()[0][2], tool.left_over()))
check("the same one again", (0, START["2.4.2"], "2.4.2", []), (install(p242), tool.says(), records()[0][2], tool.left_over()))
check("an older one: refused, nothing changed", (1 if beside else 3, START["2.4.2"], "2.4.2", []), (install(p241), tool.says(), records()[0][2], tool.left_over()))
remover = max(HOME.glob("unins*.exe"), key=lambda p: p.name)
code = run(f'"{remover}" {tool.SILENT}')
time.sleep(4)
check("the uninstaller leaves nothing", (0, {}, [], [], []), (code, files_there(), records(), tool.left_over(), shortcuts()))
look("what Windows says about the installer itself", version_record(p241))

title(f"{sys.argv[1]}: the program is running and refuses to close")
fresh()
old_program = (tool.current() if beside else HOME) / "larkspur.exe"
running = Running(f'"{old_program}" refuse')
time.sleep(3)
code = install(p241)
check("the upgrade", (0, START["2.4.1"]) if beside else (4, START["2.4.0"]), (code, tool.says()))
look("machine", tool.machine())
look("left", tool.left_over())
look("the old program", "still running" if running.process.poll() is None else "ended")
subprocess.run(["taskkill", "/f", "/im", "larkspur.exe"], capture_output=True)
check("the next upgrade, when it has ended", (0, START["2.4.2"], []), (install(p242), tool.says(), tool.left_over()))

title(f"{sys.argv[1]}: a file of the old version is open")
fresh()
with Locked(old_program.with_name("help.txt")):
    code = install(p241)
check("the upgrade", (0, START["2.4.1"]) if beside else (4, START["2.4.0"]), (code, tool.says()))
look("machine", tool.machine())
look("left", tool.left_over())
if beside:
    title("Beside: somebody has the shortcut open")
    fresh()
    with Locked(next(menu / "Larkspur.lnk" for menu in MENUS.values() if (menu / "Larkspur.lnk").exists())):
        code = install(p241)
    check("the upgrade can't switch, so the old version stays", (9, START["2.4.0"]), (code, tool.says()))
    look("machine", tool.machine())
    look("left", tool.left_over())
    check("the same one again", (0, START["2.4.1"], []), (install(p241), tool.says(), tool.left_over()))

    title("Beside: a step after the switch fails, an entry in the registry that nobody may write")
    forbidden = '\n[Registry]\nRoot: HKLM; Subkey: "SECURITY\\Larkspur"; ValueType: string; ValueName: "x"; ValueData: "nobody may write here"\n'
    fresh()
    check("an upgrade: 2.4.0 starts from the menu again", (5, START["2.4.0"], "2.4.0", []),
          (install(tool.setup("2.4.1", more=forbidden)), tool.says(), records()[0][2], tool.left_over()))
    check("the next run", (0, START["2.4.1"], []), (install(p241), tool.says(), tool.left_over()))
    clean()
    check("a first installation: nothing is left", (5, {}, [], []), (install(tool.setup("2.4.0", more=forbidden)), files_there(), records(), shortcuts()))

    title("Beside: a folder of tools, with other things in it")
    tools = LAB / "tools"
    clean()
    check("installed there", 0, install(p240, f'/DIR="{tools}"'))
    for name, file in (("customer", "thesis.docx"), ("2023", "report.txt"), ("Larkspur-7C1E.removed", "from a killed installation.txt")):
        (tools / name).mkdir()
        (tools / name / file).write_text("text")
    check("an upgrade takes away 2.4.0 and its own rubbish, and nothing else", (0, START["2.4.1"], ["2.4.1", "2023", "customer"]),
          (install(p241), tool.says(), sorted(path.name for path in tools.iterdir() if path.is_dir())))
    run(f'"{tools / "unins000.exe"}" {tool.SILENT}')
    time.sleep(4)
    check("and so does the uninstaller", (["2023/report.txt", "customer/thesis.docx"], []), (sorted(files_there(tools)), shortcuts()))
else:
    title("Swap: the folder has something else in it")
    clean()
    HOME.mkdir()
    (HOME / "thesis.docx").write_text("the customer's")
    check("refused, and it's still there", (5, ["thesis.docx"]), (install(p240), list(files_there())))
    clean()
    HOME.mkdir()
    for name in ("larkspur.exe", "uninstall.exe", "thesis.docx"):
        (HOME / name).write_text("the customer's")
    check("a portable copy among other things: refused, too", (5, ["larkspur.exe", "thesis.docx", "uninstall.exe"]), (install(p240), sorted(files_there())))
    clean()
    HOME.mkdir()
    check("an empty folder is taken", (0, START["2.4.0"]), (install(p240), tool.says()))
    shutil.copytree(HOME, HOME.with_name("Larkspur.old"))
    check("Larkspur.old, a backup made by hand, is still there after an upgrade", (0, START["2.4.1"], True),
          (install(p241), tool.says(), HOME.with_name("Larkspur.old").joinpath("larkspur.exe").exists()))

    title("Swap: a virus scanner reads the new files for three seconds")
    seen = []

    def scanner(path):
        end = time.time() + 30
        while time.time() < end:
            try:
                held = Locked(path)                            # as soon as the installer has closed it
            except OSError:
                continue
            with held:
                time.sleep(1)
                seen.append(tool.says())
                time.sleep(2)
            return

    fresh()
    thread = threading.Thread(target=scanner, args=(HOME.with_name("Larkspur.setup-new") / "help.txt",))
    thread.start()
    code = install(p241)
    seconds = run.seconds
    thread.join()
    check("the upgrade waits for it, and 2.4.0 starts in the meantime", (0, START["2.4.1"], [START["2.4.0"]], []), (code, tool.says(), seen, tool.left_over()))
    look("it took", f"{seconds:.1f} s")

    title("Swap: what a killed installation or removal has left")
    fresh()
    subprocess.run(["reg", "delete", r"HKLM\Software\Microsoft\Windows\CurrentVersion\Uninstall\Larkspur", "/f", "/reg:32"], capture_output=True)
    check("the folder is complete, but not on the list yet", (0, START["2.4.0"], "2.4.0"), (install(p240), tool.says(), records()[0][2]))
    clean()
    HOME.with_name("Larkspur.setup-old").mkdir()
    HOME.with_name("Larkspur.setup-old").joinpath("engine.dll").write_text("the rest of a removal")
    check("the rest of a removal", (0, START["2.4.0"], []), (install(p240), tool.says(), tool.left_over()))
    fresh()
    HOME.rename(HOME.with_name("Larkspur.setup-old"))
    check("killed between the two renames", (0, START["2.4.1"], []), (install(p241), tool.says(), tool.left_over()))

    title("Swap: somebody has copied the uninstaller to a folder of his own")
    fresh()
    his = LAB / "his"
    his.mkdir()
    (his / "thesis.docx").write_text("the customer's")
    shutil.copy2(HOME / "uninstall.exe", his)
    run(f'"{his / "uninstall.exe"}" /S')
    time.sleep(4)
    check("it touches neither his files nor Larkspur", (["thesis.docx", "uninstall.exe"], START["2.4.0"], "2.4.0"),
          (sorted(path.name for path in his.iterdir()), tool.says(), records()[0][2]))

    title("Swap: the uninstaller while the program is running")
    fresh()
    copy, whole = LAB / "copy.exe", files_there()
    shutil.copy2(HOME / "uninstall.exe", copy)
    running = Running(f'"{HOME / "larkspur.exe"}" refuse')
    time.sleep(3)
    code = run(f'"{HOME / "uninstall.exe"}" /S')
    time.sleep(9)
    check("nothing has been removed", (0, True, START["2.4.0"], "2.4.0", ["all users"]), (code, files_there() == whole, tool.says(), records()[0][2], shortcuts()))
    check("a copy with _?= says so", 4, run(f'"{copy}" /S _?={HOME}'))
    subprocess.run(["taskkill", "/f", "/im", "larkspur.exe"], capture_output=True)
    time.sleep(1)
    check("with _?= in the folder itself it refuses, because it is running there", (4, True), (run(f'"{HOME / "uninstall.exe"}" /S _?={HOME}'), files_there() == whole))
    check("a copy with _?=: all gone when it comes back", (0, {}, [], [], []), (run(f'"{copy}" /S _?={HOME}'), files_there(), records(), tool.left_over(), shortcuts()))
    fresh()
    Running(f'"{HOME / "uninstall.exe"}" /S', cwd=HOME).wait_for_all(30)
    check("started in the folder itself", ({}, [], [], []), (files_there(), records(), tool.left_over(), shortcuts()))
clean()
print(f"\n{len(surprises)} surprises" + "".join(f"\n  {text}" for text in surprises))
