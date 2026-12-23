"""Build Larkspur 2.4.1 for this machine, collect the evidence and seal the folder.

    python -m venv .tools && .tools/bin/pip install cyclonedx-bom pytest pip-audit cryptography
    .tools/bin/python make_release.py            (Windows: .tools\\Scripts\\python make_release.py)
"""
import json, os, platform, shutil, subprocess, sys, sysconfig, tempfile, time, venv, zipfile
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path
import xml.etree.ElementTree as ET

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, NoEncryption, PrivateFormat, PublicFormat

import bundle, parts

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
    """Every licence file the parts brought with them, in one text, and the parts that brought none."""
    text, silent = [], []
    for e in (e for e in extra if "files" in e):
        text.append(f"{'=' * 78}\n{e['name']} {e['version']}\n{'=' * 78}\n{(PRODUCT / e['licence']).read_text()}\n")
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
        subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", f"--junitxml={report}",
                        str(PRODUCT / "tests")], env=env, cwd=d, check=True, stdout=subprocess.DEVNULL)
    suite = ET.parse(report).find(".//testsuite")
    total, skipped = int(suite.get("tests")), int(suite.get("skipped"))
    failed = int(suite.get("failures")) + int(suite.get("errors"))
    return {"passed": total - skipped - failed, "failed": failed, "skipped": skipped}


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
    started = datetime.now(timezone.utc).isoformat(timespec="seconds")
    shutil.rmtree(folder, ignore_errors=True); folder.mkdir(parents=True)
    _, site = environment()
    commit = source_commit()
    product = folder / f"larkspur-2.4.1-{PLATFORM}.zip"
    extra = json.loads((PRODUCT / "extra-parts.json").read_text())
    text, silent = notices(site, extra)
    pack(site, product, text)
    generated = WORK / "generated.cdx.json"
    tool = shutil.which("cyclonedx-py", path=sysconfig.get_path("scripts"))
    run(tool, "environment", WORK / "env", "-o", generated)
    sbom = parts.complete(site, json.loads(generated.read_text()), product, extra)
    stop = parts.gate(product, sbom, INSIDE, previous_count())
    if stop:
        raise SystemExit("no release: " + "; ".join(stop))
    (folder / f"{product.stem}.cdx.json").write_text(json.dumps(sbom, indent=1))
    (folder / "provenance.json").write_text(json.dumps(provenance(product, commit, run_id, started), indent=1))
    results = test(product, folder / "tests.xml")
    today = started[:10]
    scan = subprocess.run([sys.executable, "-m", "pip_audit", "-r", str(PRODUCT / "requirements.txt"), "--no-deps", "--disable-pip",
                           "--format", "json", "--progress-spinner", "off"], capture_output=True, text=True).stdout
    (folder / "scan.json").write_text(scan)
    known = sum(len(d["vulns"]) for d in json.loads(scan)["dependencies"])
    roles = {product.name: "product", f"{product.stem}.cdx.json": "sbom", "provenance.json": "provenance",
             "tests.xml": "tests", "scan.json": "scan"}
    facts = {"version": "2.4.1", "commit": commit, "run": run_id, "tests": results,
             "scan": {"date": today, "tool": f"pip-audit {metadata.version('pip-audit')}", "database": "PyPI"},
             "tools": {"python": platform.python_version(), "cyclonedx-bom": metadata.version("cyclonedx-bom"),
                       "pytest": metadata.version("pytest")},
             "not kept": ["build log", "coverage report"]}
    bundle.seal(folder, roles, facts, signing_key())
    print(f"{folder.name}: {product.stat().st_size:,} byte product, {sum(1 for _ in parts.walk(sbom['components']))} parts, tests {results}, "
          f"{known} known flaws, no licence text from {silent or 'nobody'}")


if __name__ == "__main__":
    WORK.mkdir(exist_ok=True)
    make(WORK / "attempt-1", "https://ci.larkspur.example/runs/812/attempts/1")
    time.sleep(2)
    make(WORK / "release", "https://ci.larkspur.example/runs/812/attempts/2")
