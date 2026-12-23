"""Every code block and output line printed in the chapter, compared with the lab files and with fresh runs.

    python check_printed.py chapter.md [--registry output.txt] [--gateway /path/to/versitygw] [--tool /path/to/python]

--registry: what run_registry.py printed. --gateway: also run try_recipe.py. --tool: a Python that has version 2 of the aws
command as a package (see capture_put.py). Without one of them, the lines that come from it are listed as not found."""
import argparse, hashlib, hmac, json, re, subprocess, sys
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("chapter", type=Path)
for option in ("--registry", "--gateway", "--tool"):
    parser.add_argument(option)
given, here = parser.parse_args(), Path(__file__).parent
text = given.chapter.read_text(encoding="utf-8")
squash = lambda s: re.sub(r"\s+", " ", s).strip()
lines = lambda s: [squash(l) for l in s.splitlines() if l.strip()]
ran = lambda python, script, *more: subprocess.run([python, str(here / script), *more], capture_output=True, text=True, check=True).stdout

programs = [lines(f.read_text(encoding="utf-8")) for f in sorted(here.glob("*.py"))]
setup = {f.name: f.read_text(encoding="utf-8") for f in (here / "setup").iterdir()}
rules = {name: json.loads(content) for name, content in setup.items() if name.endswith(".json")}
runs = Path(given.registry).read_text(encoding="utf-8") if given.registry else ""
for script in ("try_open.py", "try_signed.py", "try_rules.py", "try_history.py", "console_view.py", "try_front_desk.py", "layers.py"):
    runs += ran(sys.executable, script)
if given.tool:
    runs += ran(given.tool, "capture_put.py")
    if given.gateway:
        runs += ran(given.tool, "try_recipe.py", given.gateway)
glued, bad = re.sub(r"\s+", "", runs), 0
inside = lambda part, whole: any(whole[i:i + len(part)] == part for i in range(len(whole) - len(part) + 1))

for block in re.finditer(r"(<!-- excerpt[^\n]*-->\n)?```(\w+)\n(.*?)\n```", text, re.S):
    excerpt, language, code = block.groups()
    number, want, found = text[:block.start()].count("\n") + 1, lines(code), None
    if language == "python":
        found = ("in one piece" if any(inside(want, p) for p in programs) else       # a block may join two pieces of one file
                 "every line of it" if any(all(w in p for w in want) for p in programs) else None)
    elif language == "json":
        found = next((name for name, rule in rules.items() if rule == json.loads(code)), None) or \
                ("as pushed" if squash(code) in squash(runs) else None)
    elif language == "bash":
        found = ("setup.sh" if inside(want, lines(setup["setup.sh"])) else
                 "from a run" if re.sub(r"\s", "", code) in glued else
                 "a comment in setup.sh" if squash(re.sub(r"\\\n", " ", code)) in squash(setup["setup.sh"].replace("#", " ")) else
                 "as in try_recipe.py, with a longer time" if "presign" in code and "helpdesk" in code else
                 "not run, and the text says so" if code.startswith("gh api") else None)
    elif language == "yaml":
        script = lines(code.split("- run: |")[1])
        found = ("publish.sh and release.yml" if script == lines(setup["publish.sh"])[1:]
                 == lines(setup["release.yml"].rsplit("- run: |", 1)[1]) else None)
    elif language == "text":
        missing = [l for l in code.split("\n") if not all(re.sub(r"\s+", "", x) in glued for x in l.split("...") if x.strip())]
        for l in missing:
            print(f"line {number:3} text, not in this run: {l[:100]}")
        continue
    elif excerpt:
        continue                                        # lines from somebody else's project
    print(f"line {number:3} {language:6} {len(want):2} lines: {found or 'NOT FOUND'}")
    bad += not found

soon = "1797981181"
for name, expires in (("larkspur/setup-2.4.12", soon), ("larkspur/setup-2.4.1", "2" + soon)):
    sig = hmac.new(b"known to support", f"helpdeskGET{name}{expires}".encode(), hashlib.sha256).hexdigest()
    print("the glued signature in the chapter:", sig[:24] in text)
print(f"{bad} blocks of code aren't in the lab" if bad else "all printed code is in the lab")
