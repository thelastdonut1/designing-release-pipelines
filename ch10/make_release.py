"""Build Larkspur 2.4.1 for this machine, collect the evidence and seal the folder.

    python -m venv .tools && .tools/bin/pip install cyclonedx-bom pytest pip-audit cryptography
    .tools/bin/python make_release.py [decisions.json]            (Windows: .tools\\Scripts\\python make_release.py)

The file of decisions is a person's work, one for each finding of the scan (see decided.py). Without it a stand-in decides, so
that the program runs on any day, whatever the database knows by then. Two more files stand in for what GitHub knows about a
release, because this one is built on a desk: settings.json, sealed with the rest, which Chapter 12's settings.py saves in a real
pipeline, and run.json, which Chapter 13's run_record.py writes when the run is over. That is after the seal, so it lies beside
the folder.
"""
import hashlib, json, os, platform, re, shutil, subprocess, sys, sysconfig, tempfile, time, venv, zipfile
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path
import xml.etree.ElementTree as ET

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, NoEncryption, PrivateFormat, PublicFormat

import bundle, decided, parts, scan, stamp

HERE = Path(__file__).parent
PRODUCT = HERE / "product"
WORK = HERE / "out"
INSIDE = {"pkg:pypi/cryptography", "pkg:generic/openssl", "pkg:pypi/pillow", "pkg:generic/libpng", "pkg:pypi/appdirs"}
PLATFORM = {"Windows": "win", "Darwin": "macos", "Linux": "linux"}[platform.system()] + "-" + (
    "arm64" if platform.machine().lower() in ("arm64", "aarch64") else "x64")


def run(*args, **kw) -> str:
    return subprocess.run([str(a) for a in args], check=True, capture_output=True, text=True, **kw).stdout


def environment() -> tuple:
    env = WORK / "env"
    if not env.exists():
        venv.create(env, with_pip=True)
    python = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    run(python, "-m", "pip", "install", "-q", "--disable-pip-version-check", "-r", PRODUCT / "requirements.txt")
    return python, Path(run(python, "-c", "import sysconfig; print(sysconfig.get_path('purelib'))").strip())


def notices(site: Path, extra: list) -> tuple:
    """Every license file the parts brought with them, in one text, and the parts that brought none."""
    text, silent = [], []
    for e in (e for e in extra if "files" in e):
        text.append(f"{'=' * 78}\n{e['name']} {e['version']}\n{'=' * 78}\n{(PRODUCT / e['license']).read_text()}\n")
    for d in sorted(metadata.distributions(path=[str(site)]), key=lambda d: d.metadata["Name"].lower()):
        name = d.metadata["Name"]
        if name == "pip":
            continue
        files = [f for f in d.files or [] if "dist-info" in str(f) and "licen" in str(f).lower()]
        texts = [d.locate_file(f).read_text(encoding="utf-8", errors="replace") for f in files]
        text += [f"{'=' * 78}\n{name} {d.version}\n{'=' * 78}\n{t}\n" for t in texts]
        silent += [] if texts else [name]
    return "\n".join(text), silent


def pack(site: Path, out: Path, notice: str) -> None:
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("THIRD-PARTY-NOTICES.txt", notice)
        for f in sorted((PRODUCT / "larkspur").rglob("*.py")):
            z.write(f, f.relative_to(PRODUCT))
        for f in sorted(p for p in site.rglob("*") if p.is_file()):
            rel = f.relative_to(site)
            if rel.parts[0] != "pip" and not rel.parts[0].startswith("pip-") and "__pycache__" not in rel.parts:
                z.write(f, Path("lib") / rel)


def test(product: Path, report: Path) -> dict:
    """Run the tests against the packed file, not against the working copy."""
    with tempfile.TemporaryDirectory() as d:
        zipfile.ZipFile(product).extractall(d)
        env = {**os.environ, "PYTHONPATH": os.pathsep.join([d, str(Path(d) / "lib")]), "PRODUCT": str(product)}
        subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", f"--rootdir={PRODUCT}", f"--junitxml={report}",
                        str(PRODUCT / "tests")], env=env, cwd=d, check=True, stdout=subprocess.DEVNULL)
    without_names(report)
    suite = ET.parse(report).find(".//testsuite")
    total, skipped = int(suite.get("tests")), int(suite.get("skipped"))
    failed = int(suite.get("failures")) + int(suite.get("errors"))
    return {"passed": total - skipped - failed, "failed": failed, "skipped": skipped}


def without_names(report: Path) -> None:
    """Take out the machine's name and our folders' names. The place where this goes can't delete them later."""
    text = re.sub(r' hostname="[^"]*"', "", report.read_text(encoding="utf-8"))
    report.write_text(text.replace(str(PRODUCT) + os.sep, ""), encoding="utf-8")


def release_record(product: Path, commit: str, run_id: str) -> dict:
    """Chapter 2's record: the hash of the package and of every file in it, to find a release from an installed file."""
    with zipfile.ZipFile(product) as z:
        inside = [{"name": n, "sha256": hashlib.sha256(z.read(n)).hexdigest()} for n in sorted(z.namelist())]
    return {"version": "2.4.1", "commit": commit, "build": run_id,
            "files": [{"name": product.name, "sha256": bundle.sha256(product), "contains": inside}]}


def decide(findings: list, today: str) -> list:
    """What people have written down about these findings, or a stand-in that says the same about each."""
    if len(sys.argv) > 1:
        return json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    return [{"flaw": f["flaw"], "part": f["part"], "decision": "accepted", "by": "nobody: a stand-in for this demonstration", "on": today,
             "why": "a person writes the reason here, and how they know", "look again": "9999-12-31"} for f in findings]


def settings(asked: str) -> dict:
    """What settings.py of Chapter 12 prints, if there is nothing to ask."""
    return {"repository": "none: a stand-in for this demonstration", "asked": asked, "environments": {}, "rulesets": {}}


def provenance(product: Path, commit: str, run_id: str, started: str) -> dict:
    return {
        "_type": "https://in-toto.io/Statement/v1",
        "subject": [{"name": product.name, "digest": {"sha256": bundle.sha256(product)}}],
        "predicateType": "https://slsa.dev/provenance/v1",
        "predicate": {
            "buildDefinition": {
                "buildType": "https://larkspur.example/build/v1",
                "externalParameters": {"version": product.name.split("-")[1], "platform": PLATFORM},
                "resolvedDependencies": [{"uri": "git+https://git.larkspur.example/larkspur",
                                          "digest": {"gitCommit": commit}}]},
            "runDetails": {"builder": {"id": "https://larkspur.example/builders/desk"},
                           "metadata": {"invocationId": run_id, "startedOn": started}}}}


def source_commit() -> str:
    repo = Path(tempfile.mkdtemp()) / "source"           # not in out/: Windows won't delete Git's read-only files
    shutil.copytree(PRODUCT, repo, ignore=shutil.ignore_patterns("__pycache__"))      # left there by the tests
    who = ("-c", "user.name=Larkspur", "-c", "user.email=build@larkspur.example", "-c", "commit.gpgsign=false")
    run("git", "init", "-q", cwd=repo); run("git", "add", "-A", cwd=repo)
    stamp = {**os.environ, "GIT_AUTHOR_DATE": "2026-03-09T12:00:00Z", "GIT_COMMITTER_DATE": "2026-03-09T12:00:00Z"}
    run("git", *who, "commit", "-q", "-m", "Larkspur 2.4.1", cwd=repo, env=stamp)
    return run("git", "rev-parse", "HEAD", cwd=repo).strip()


def signing_key() -> Ed25519PrivateKey:
    path = WORK / "key.bin"                              # a real pipeline keeps this somewhere safer (Chapter 9)
    if not path.exists():
        key = Ed25519PrivateKey.generate()
        path.write_bytes(key.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption()))
        (WORK / "key.pub").write_bytes(key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw))
    return Ed25519PrivateKey.from_private_bytes(path.read_bytes())


def previous_count() -> int:
    """How many entries the last list had. Here the last list is the first attempt's, if there is one."""
    before = list((WORK / "attempt-1").glob("*.cdx.json"))
    return sum(1 for _ in parts.walk(json.loads(before[0].read_text())["components"])) if before else 0


def make(folder: Path, run_id: str) -> None:
    def now() -> str:
        return datetime.now(timezone.utc).isoformat(timespec="seconds")

    def note(step: str, answer: str) -> None:                       # the record of the run (Chapter 13)
        steps.append({"step": step, "ended": now(), "answer": answer})

    started, steps = now(), []
    shutil.rmtree(folder, ignore_errors=True); folder.mkdir(parents=True)
    _, site = environment()
    commit = source_commit()
    product = folder / f"larkspur-2.4.1-{PLATFORM}.zip"
    extra = json.loads((PRODUCT / "extra-parts.json").read_text())
    text, silent = notices(site, extra)
    pack(site, product, text)
    note("build and pack", f"{product.name}, no license text from {', '.join(silent) or 'nobody'}")
    generated = WORK / "generated.cdx.json"
    tool = shutil.which("cyclonedx-py", path=sysconfig.get_path("scripts"))
    run(tool, "environment", WORK / "env", "-o", generated)
    sbom = parts.complete(site, json.loads(generated.read_text()), product, extra)
    stop = parts.gate(product, sbom, INSIDE, previous_count())
    if stop:
        raise SystemExit("no release: " + "; ".join(stop))
    note("gate: parts list", f"{sum(1 for _ in parts.walk(sbom['components']))} parts, nothing missing that we know of")
    (folder / f"{product.stem}.cdx.json").write_text(json.dumps(sbom, indent=1))
    (folder / "provenance.json").write_text(json.dumps(provenance(product, commit, run_id, started), indent=1))
    results = test(product, folder / "tests.xml")
    note("gate: tests of the packed file", f"{results['passed']} passed, {results['failed']} failed, {results['skipped']} skipped")
    found = scan.scan(sbom, product)
    (folder / "scan.json").write_text(json.dumps(found, indent=1))
    decisions = decide(found["findings"], found["date"])
    (folder / "decisions.json").write_text(json.dumps(decisions, indent=1))
    waiting = decided.undecided(found["findings"], decisions, found["date"])
    if waiting:
        raise SystemExit("no release, no decision yet: " + "; ".join(waiting))
    note("gate: a decision for each finding", f"findings: {len(found['findings'])}, all decided")
    (folder / "record.json").write_text(json.dumps(release_record(product, commit, run_id)))
    (folder / "settings.json").write_text(json.dumps(settings(now()), indent=1))
    roles = {product.name: "product", f"{product.stem}.cdx.json": "sbom", "provenance.json": "provenance", "tests.xml": "tests",
             "scan.json": "scan", "decisions.json": "decisions", "record.json": "release record", "settings.json": "settings of that day"}
    facts = {"version": "2.4.1", "commit": commit, "run": run_id, "tests": results,
             "scan": {k: found[k] for k in ("date", "tool", "database")},
             "tools": {"python": platform.python_version(), "cyclonedx-bom": metadata.version("cyclonedx-bom"),
                       "pytest": metadata.version("pytest")},
             "kept for a year": ["build log"], "not kept": ["coverage report"]}
    key = signing_key()
    bundle.seal(folder, roles, facts, key)
    fingerprint = hashlib.sha256(key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)).hexdigest()[:16]
    note("seal", f"{bundle.LIST}, signed with key {fingerprint}")
    if stamp.HAVE_OPENSSL:
        stamp.stamp(folder / bundle.SIGNATURE, folder / bundle.STAMP, WORK / "clock")
        note("time stamp", bundle.STAMP)
    beside = folder.with_name(folder.name + ".later")
    shutil.rmtree(beside, ignore_errors=True); beside.mkdir()
    raw = json.dumps({"run": run_id, "commit": commit, "started": started, "machine": platform.platform(), "steps": steps}, indent=1).encode()
    (beside / "run.json").write_bytes(raw)
    (beside / "run.json.sig").write_bytes(key.sign(raw))
    print(f"{folder.name}: {product.stat().st_size:,} byte product, {sum(1 for _ in parts.walk(sbom['components']))} parts, tests {results}, "
          f"{len(found['findings'])} known flaws, nobody asked about {len(found['nobody asked about'])} entries, "
          f"no license text from {silent or 'nobody'}")


if __name__ == "__main__":
    WORK.mkdir(exist_ok=True)
    if stamp.HAVE_OPENSSL:
        stamp.make_clock(WORK / "clock")
    make(WORK / "attempt-1", "https://ci.larkspur.example/runs/812/attempts/1")
    time.sleep(2)
    make(WORK / "release", "https://ci.larkspur.example/runs/812/attempts/2")
