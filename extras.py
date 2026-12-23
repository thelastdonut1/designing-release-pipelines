"""Run the programs that need real files, on whatever system this is. For the test branch only.

    python extras.py [path/to/python3.11]
"""
import io, json, os, platform, shutil, subprocess, sys, sysconfig, tarfile, tempfile, time, urllib.request, zipfile
from pathlib import Path

ROOT, WIN, MAC = Path(__file__).resolve().parent, os.name == "nt", sys.platform == "darwin"
T = Path(tempfile.mkdtemp()).resolve()
ENV = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUNBUFFERED": "1"}
SCRIPTS = Path(sysconfig.get_path("scripts"))
bad = []


def fetch(url, name=None):
    target = T / "files" / (name or url.rsplit("/", 1)[1])
    target.parent.mkdir(exist_ok=True)
    if not target.exists():
        with urllib.request.urlopen(url, timeout=120) as r, open(target, "wb") as f:
            shutil.copyfileobj(r, f)
    return target


def show(label, command, cwd, expected=0, env=None, limit=900):
    started = time.monotonic()
    try:
        done = subprocess.run([str(c) for c in command], cwd=cwd, env={**ENV, **(env or {})}, timeout=limit, stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
        code, out = done.returncode, done.stdout
    except subprocess.TimeoutExpired as late:
        code, out = f"no end after {limit} s", (late.stdout or b"").decode("utf-8", "replace")
    except OSError as error:
        code, out = "didn't start", str(error)
    good = code == expected
    print(f"== {label}: {'ok' if good else f'FAILED ({code})'}, {time.monotonic() - started:.1f} s\n{out}", flush=True)
    if not good: bad.append(label)
    return out


def copy(chapter):
    folder = T / chapter
    if not folder.exists():
        shutil.copytree(ROOT / chapter, folder, ignore=shutil.ignore_patterns("__pycache__"))
    return folder


def lab(chapter, program, *arguments, expected=0, env=None, label=None, python=sys.executable, limit=900):
    words = " ".join(Path(str(a)).name if os.sep in str(a) else str(a) for a in arguments)
    return show(label or f"{chapter}/{program} {words}".rstrip(), [python, program, *arguments], copy(chapter), expected, env, limit)


def git(*args, cwd=T):
    subprocess.run(["git", *map(str, args)], cwd=cwd, check=True, capture_output=True)


def part(name):
    def wrap(f):
        if os.environ.get("ONLY") and not name.startswith(tuple(os.environ["ONLY"].split())): return
        try:
            f()
        except Exception as error:                       # one missing file must not hide the rest
            print(f"== {name}: FAILED (preparation), 0 s\n{type(error).__name__}: {error}", flush=True); bad.append(name)
    return wrap


GH = "https://github.com/cli/cli/releases/download"


@part("ch02/versions and boxes")
def _():
    boxes = [fetch(f"{GH}/v2.89.0/gh_2.89.0_linux_amd64.{kind}") for kind in ("tar.gz", "deb", "rpm")]
    lab("ch02", "three_boxes.py", *boxes)
    with zipfile.ZipFile(fetch(f"{GH}/v2.89.0/gh_2.89.0_windows_amd64.zip")) as z:
        (T / "gh289.exe").write_bytes(z.read(next(n for n in z.namelist() if n.endswith("gh.exe"))))
    lab("ch02", "exe_version.py", T / "gh289.exe")
    show("ch02/go version -m gh.exe", ["go", "version", "-m", T / "gh289.exe"], T)


@part("ch02/lists made with a shell")
def _():
    folder = copy("ch02")
    (folder / "app.exe").write_bytes(b"one program"); (folder / "other.exe").write_bytes(b"another one")
    with zipfile.ZipFile(folder / "larkspur-2.4.1.zip", "w") as z: z.write(folder / "app.exe", "app.exe")
    python = Path(sys.executable).as_posix()
    line1, line2 = "git ls-remote --tags https://github.com/cli/cli > tags.txt", f"& '{python}' release_record.py make 2.4.1 0123456789abcdef 1841 larkspur-2.4.1.zip >> releases.jsonl"
    shells = {"bash": ["bash", "-c"], "pwsh": ["pwsh", "-NoProfile", "-Command"], "powershell": ["powershell", "-NoProfile", "-Command"]}
    for name, start in shells.items():
        if not shutil.which(start[0]): continue
        for made in ("tags.txt", "releases.jsonl"): (folder / made).unlink(missing_ok=True)
        for line in (line1, line2 if name != "bash" else line2.removeprefix("& ")):
            subprocess.run([shutil.which(start[0]), *start[1:], line], cwd=folder, env=ENV, capture_output=True)
        print(f"-- {name}: tags.txt starts with {(folder / 'tags.txt').read_bytes()[:6]!r}, releases.jsonl with {(folder / 'releases.jsonl').read_bytes()[:6]!r}", flush=True)
        lab("ch02", "last_line.py", "tags.txt", label=f"ch02/last_line.py tags.txt ({name})")
        lab("ch02", "release_record.py", "whatis", "releases.jsonl", "app.exe", "other.exe", label=f"ch02/release_record.py whatis ({name})")


@part("ch02/repositories")
def _():
    git("init", "-q", "agent"); git("-C", "agent", "fetch", "-q", "--depth", "1", "https://github.com/mtconnect/cppagent", "refs/tags/v2.8.0.8:refs/tags/v2.8.0.8")
    show("ch02/git --version", ["git", "--version"], T)
    lab("ch02", "archive_twice.py", T / "agent", "v2.8.0.8")
    git("clone", "-q", "--bare", "--filter=tree:0", "https://github.com/moby/buildkit", "buildkit.git")
    lab("ch02", "two_products.py", T / "buildkit.git", "6cb726f20eda9d3afb13a33d62cad0175aba21d9")


if sys.platform == "linux":
    @part("ch03/an empty program")
    def _():
        folder = copy("ch03"); (folder / "empty.c").write_text("int main(void) { return 0; }\n")
        subprocess.run(["gcc", "empty.c", "-o", "empty"], cwd=folder, check=True)
        lab("ch03", "needs.py", "empty", "--oldest", "2.31", expected=1)


@part("ch04/a registry")
def _():
    git("init", "-q", "registry"); git("-C", "registry", "fetch", "-q", "--depth", "1", "https://github.com/distribution/distribution", "0a5ef80bdc1bb46ad220fc9a7c02a318c76edb86")
    git("-C", "registry", "checkout", "-q", "FETCH_HEAD")
    program = T / ("registry.exe" if WIN else "registry-program")
    show("ch04/go build registry", ["go", "build", "-mod=vendor", "-o", program, "./cmd/registry"], T / "registry")
    lab("ch04", "run_registry.py", program, shutil.which("moto_server"))


@part("ch05/looking at releases")
def _():
    lab("ch05", "package_contents.py", *[f"{GH}/v{v}/gh_{v}_linux_amd64.tar.gz" for v in ("2.85.0", "2.86.0", "2.87.0", "2.88.0", "2.89.0")], expected=1)
    names = ("gh_2.89.0_linux_amd64.deb", "gh_2.89.0_macOS_arm64.zip")
    every = fetch(f"{GH}/v2.89.0/gh_2.89.0_checksums.txt").read_text().splitlines()
    short = [l for l in every if l.split()[1] in names]
    (T / "short.txt").write_text("\n".join(short) + "\n")
    lab("ch05", "outside.py", f"{GH}/v2.89.0", T / "short.txt", "--newest", "https://github.com/cli/cli/releases/latest", "--version", "v2.89.0", label="ch05/outside.py (two files)")
    (T / "never.txt").write_text("\n".join(short) + "\n" + "0" * 64 + "  gh_2.89.0_linux_riscv64.tar.gz\n")
    lab("ch05", "outside.py", f"{GH}/v2.89.0", T / "never.txt", expected=1, label="ch05/outside.py (and one that was never built)")


    lab("ch05", "unreleased.py", "https://github.com/cli/cli", "gh_{version}_checksums.txt", "--tags", "3")


if sys.platform == "linux":
    @part("ch04/the recipe")
    def _():
        import hashlib
        packed = fetch("https://github.com/versity/versitygw/releases/download/v1.12.0/versitygw_v1.12.0_Linux_x86_64.tar.gz")
        assert hashlib.sha256(packed.read_bytes()).hexdigest() == "15b44981a0e50e3c96eaa44c416b396a12122fe3f625e71f2db1c26cf36d508e"
        with tarfile.open(packed) as archive: archive.extractall(T / "gateway", filter="data")
        gateway = next((T / "gateway").rglob("versitygw_*/versitygw"))
        lab("ch04", "try_recipe.py", gateway)
        lab("ch04", "try_recipe.py", gateway, "setup/release.yml")

    @part("ch05/a repository for dnf")
    def _():
        lab("ch05", "dnf_repository.py", *[fetch(f"{GH}/v{v}/gh_{v}_linux_amd64.rpm") for v in ("2.88.0", "2.89.0")])


@part("ch04/the rules, simulated")
def _():
    subprocess.run([shutil.which("npm"), "install", "--prefix", copy("ch04"), "--no-save", "--no-audit", "--no-fund", "--silent", "@cloud-copilot/iam-simulate@0.1.173"], check=True)
    show("ch04/rules.mjs", ["node", "rules.mjs"], copy("ch04"))


@part("ch07/packed with PyInstaller")
def _():
    show("ch07/pyinstaller larkspur.py", [sys.executable, "-m", "PyInstaller", "--noconfirm", "--log-level", "ERROR", "--distpath", T / "packed", "larkspur.py"], copy("ch07") / "setup_exe")
    program = next(p for p in (T / "packed" / "larkspur").iterdir() if p.stem == "larkspur" and p.suffix in ("", ".exe"))
    lab("ch07", "inside_pyinstaller.py", program)
    lab("ch03", "toolchains.py", label="ch03/toolchains.py (with PyInstaller)")


@part("ch08/tufup")
def _():
    subprocess.run([sys.executable, "-m", "venv", T / "tufup"], check=True)
    python = T / "tufup" / ("Scripts/python.exe" if WIN else "bin/python")
    subprocess.run([python, "-m", "pip", "install", "-q", "--disable-pip-version-check", "tufup==0.10.0"], check=True)
    lab("ch08", "tufup_slots.py", python=python)


if not WIN:
    @part("appE/uploads")
    def _():
        away = os.pathsep.join(p for p in os.environ["PATH"].split(os.pathsep) if Path(p).resolve() != SCRIPTS.resolve())      # version 1 of aws lies there (on a Mac behind a link)
        copy("ch12")
        lab("appE", "try_uploads.py", env={"PATH": away})
        lab("appE", "try_pointer.py", "../ch12/after/larkspur.yml", env={"PATH": away})


@part("ch06/schedule")
def _():
    lab("ch06", "support_lines.py", fetch("https://raw.githubusercontent.com/nodejs/Release/main/schedule.json"))


@part("ch07/packages for Windows")
def _():
    lab("ch07", "msi_tables.py", fetch(f"{GH}/v2.108.0/gh_2.108.0_windows_amd64.msi"), "File:FileName,FileSize,Component_", "Environment:Name,Value,Component_", "Registry:Key,Name,Value",
        "InstallExecuteSequence:Sequence,Action")
    for spec, name, word in (("uv==0.14.0", "uv-0.14.0", "uvx"), ("numpy==2.3.4", "numpy-2.3.4", "_multiarray_umath.")):
        subprocess.run([sys.executable, "-m", "pip", "download", "-q", "--no-deps", "--only-binary=:all:", "--platform", "win_amd64", "--python-version", "313", "-d", T / "wheels", spec], check=True, env=ENV)
        lab("ch07", "imports.py", next((T / "wheels").glob(f"{name}-*.whl")), word)


@part("ch08/sending less")
def _():
    show("ch08/npm install app-builder-lib", [shutil.which("npm"), "install", "--prefix", T / "blocks", "--no-save", "--no-audit", "--no-fund", "--silent", "app-builder-lib@27.0.0-alpha.18"], T)
    lab("ch08", "deltas.py", env={"NODE_MODULES": str(T / "blocks" / "node_modules")})
    for v in ("0.13.16", "0.13.17"):
        subprocess.run([sys.executable, "-m", "pip", "download", "-q", "--no-deps", "--only-binary=:all:", "--platform", "manylinux_2_17_x86_64", "-d", T / "uv", f"uv=={v}"], check=True, env=ENV)
    old, new = (T / f"uv-{v}" for v in ("0.13.16", "0.13.17"))
    for program in (old, new):
        with zipfile.ZipFile(next((T / "uv").glob(program.name + "-*.whl"))) as z:
            program.write_bytes(z.read(next(n for n in z.namelist() if n.endswith("/scripts/uv"))))
    lab("ch08", "pair_delta.py", old, new)


@part("ch09/signed programs")
def _():
    with zipfile.ZipFile(fetch(f"{GH}/v2.108.0/gh_2.108.0_windows_amd64.zip")) as z:
        (T / "gh.exe").write_bytes(z.read(next(n for n in z.namelist() if n.endswith("gh.exe"))))
    with zipfile.ZipFile(fetch(f"{GH}/v2.108.0/gh_2.108.0_macOS_arm64.zip")) as z:
        (T / "gh-mac").write_bytes(z.read(next(n for n in z.namelist() if n.endswith("bin/gh"))))
    lab("ch09", "show_certificate.py", T / "gh.exe"); lab("ch09", "authenticode.py", T / "gh.exe"); lab("ch09", "authenticode_changes.py", T / "gh.exe")
    lab("ch09", "macos_pages.py", T / "gh-mac")
    lab("ch09", "linux_packages.py", fetch(f"{GH}/v2.108.0/gh_2.108.0_linux_amd64.rpm"), fetch(f"{GH}/v2.108.0/gh_2.108.0_linux_amd64.deb"))
    lab("ch09", "appended_data.py", fetch("https://github.com/notepad-plus-plus/notepad-plus-plus/releases/download/v8.7/npp.8.7.Installer.x64.exe"))


@part("ch09/minisign 2.0.1")
def _():
    git("init", "-q", "minisign"); git("-C", "minisign", "fetch", "-q", "--depth", "1", "https://github.com/jedisct1/minisign", "f395748aecdbfb85cbcd94e3eaf96865cb1e3859")
    git("-C", "minisign", "checkout", "-q", "FETCH_HEAD")
    show("ch09/zig build minisign", [sys.executable, "-m", "ziglang", "build", "--release=small", *([] if MAC else ["-Dwithout-libsodium"])], T / "minisign")
    program = next(p for p in (T / "minisign" / "zig-out" / "bin").iterdir() if p.stem == "minisign" and p.suffix in ("", ".exe"))
    lab("ch09", "renamed.py", program); lab("ch09", "signed_list.py", program); lab("ch09", "spare_key.py", program)
    if not WIN: lab("ch09", "list_by_hand.py", program)


@part("ch10/evidence")
def _():
    lab("ch10", "make_release.py")
    out = copy("ch10") / "out"
    python = out / "env" / ("Scripts/python.exe" if WIN else "bin/python")
    lab("ch10", "ask_the_program.py", python=python)
    with zipfile.ZipFile(next((out / "release").glob("*.zip"))) as z: z.extractall(out / "unpacked")
    show("ch10/blint", [SCRIPTS / ("blint.exe" if WIN else "blint"), "sbom", "-q", "-i", "out/unpacked/lib", "-o", "out/blint.cdx.json"], copy("ch10"))
    lab("ch10", "who_lists_what.py")
    shutil.copy(out / "generated.cdx.json", out / "generator.cdx.json"); shutil.copy(next((out / "release").glob("*.cdx.json")), out / "completed.cdx.json")
    lab("ch10", "fields.py", "out/generator.cdx.json", "out/completed.cdx.json")
    lab("ch09", "get_data.py", label="ch09/get_data.py (for chapter 10)")
    lab("ch10", "old_certificate.py", copy("ch09") / "data" / "unmerged" / "trusted_root.jsonl")
    node = copy("ch10") / "node"
    show("ch10/npm install in node/", [shutil.which("npm"), "ci", "--no-audit", "--no-fund", "--silent"], node)
    show("ch10/node/two_formats.mjs", ["node", "two_formats.mjs"], node)
    show("ch10/node/src/index.js", ["node", "src/index.js"], node)


if WIN:
    @part("ch11/other people's answers")
    def _():
        lab("ch11", "cross_check.py", env={"SEMVER_DIR": str(ROOT / "ch02")})


@part("ch12/a tarball and its tag")
def _():
    git("init", "-q", "xz"); git("-C", "xz", "fetch", "-q", "--depth", "1", "https://github.com/tukaani-project/xz", "refs/tags/v5.6.2:refs/tags/v5.6.2")
    lab("ch12", "tarball_vs_tag.py", T / "xz", "v5.6.2", fetch("https://github.com/tukaani-project/xz/releases/download/v5.6.2/xz-5.6.2.tar.gz"))


@part("ch13/drill")
def _():
    lab("ch13", "drill.py", "https://github.com/pypa/packaging", "packaging", "17.1", "20.5", "21.3", "24.0", "26.4")
    if len(sys.argv) > 1:
        lab("ch13", "guess.py", "https://github.com/pypa/packaging", "packaging", "20.9", "21.0", "21.2", "21.3", python=sys.argv[1])


print(f"{len(bad)} failed: {', '.join(bad)}" if bad else "all passed")
sys.exit(bool(bad))
