"""The two careful scripts, larkspur.iss and larkspur.nsi: do they do what their comments say?   python try_careful.py Beside|Swap"""
import shutil, subprocess, sys, time
import careful
from answers import check, look, surprises, title
from larkspur import HOME, LAB, clean, files_there, records, version_record
from processes import Locked, Running, run

LAB.mkdir(exist_ok=True)
tool = getattr(careful, sys.argv[1])
beside = tool is careful.Beside
p240, p241, p242 = (tool.setup(version) for version in ("2.4.0", "2.4.1", "2.4.2"))
START = {version: f"larkspur {version} with engine {version}" for version in ("2.4.0", "2.4.1", "2.4.2")}


def install(package):
    return run(tool.silently(package), 60)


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
check("the uninstaller leaves nothing", (0, {}, [], []), (code, files_there(), records(), tool.left_over()))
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
if not beside:
    title("Swap: the folder has something else in it")
    clean()
    HOME.mkdir()
    (HOME / "thesis.docx").write_text("the customer's")
    check("refused, and it's still there", (5, ["thesis.docx"]), (install(p240), list(files_there())))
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
clean()
print(f"\n{len(surprises)} surprises" + "".join(f"\n  {text}" for text in surprises))
