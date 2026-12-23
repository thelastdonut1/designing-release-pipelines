"""Run every registry experiment: python run_registry.py /path/to/registry [/path/to/moto_server]"""
import os, subprocess, sys, tempfile, time, urllib.request
from datetime import datetime, timezone
from pathlib import Path

here, binary = Path(__file__).parent, sys.argv[1]
work = Path(tempfile.mkdtemp(prefix="registry-"))


def serve(config):
    p = subprocess.Popen([binary, "serve", config], cwd=work, stderr=subprocess.DEVNULL)
    time.sleep(3)
    return p


def run(script):
    print(f"\n######## {script}", flush=True)
    subprocess.run([sys.executable, here / script], check=True)


plain = (here / "registry.yml").read_text()
(work / "plain.yml").write_text(plain)
(work / "delete.yml").write_text(plain.replace("storage:\n", "storage:\n  delete: {enabled: true}\n"))
p = serve("plain.yml")
run("registry_push.py")
root = work / "registry-data/docker/registry/v2"
print("\n-------- on disk")
for f in sorted(root.glob("blobs/*/*/*/data"), key=lambda f: f.stat().st_size):
    print(f"{f.stat().st_size:3} bytes  {f.parent.relative_to(root / 'blobs')}")
for t in sorted(root.glob("repositories/larkspur/_manifests/tags/*/current/link")):
    print(f"tag {t.parent.parent.name}: {t.read_text()} ({t.stat().st_size} characters)")
run("registry_more.py")
run("registry_resolve.py")
p.terminate(); p.wait()
subprocess.run([sys.executable, "-c", f"import shutil; shutil.rmtree({str(work / 'registry-data')!r})"], check=True)
p = serve("delete.yml")
subprocess.run([sys.executable, here / "registry_push.py"], check=True, stdout=subprocess.DEVNULL)
run("registry_delete.py")
p.terminate(); p.wait()
count = lambda: len(list(root.glob("blobs/*/*/*/data")))
before = count()
subprocess.run([binary, "garbage-collect", "delete.yml"], cwd=work, check=True, capture_output=True)
print(f"blobs on disk before garbage collection {before}, after {count()}")

if len(sys.argv) > 2:
    from presign import presign
    import registry_push
    from registry_push import ask, digest
    registry_push.HOST = "127.0.0.1:46217"      # it reads its own argument when run directly
    (work / "s3.yml").write_text((here / "registry-s3.yml").read_text())
    m = subprocess.Popen([sys.argv[2], "-H", "127.0.0.1", "-p", "46218"], stderr=subprocess.DEVNULL, stdout=subprocess.DEVNULL)
    time.sleep(4)
    now = datetime.now(timezone.utc)
    make = presign("PUT", "127.0.0.1:46218", "larkspur-registry", "AKIDEXAMPLE", "not-a-secret", "us-east-1", now, 60)
    urllib.request.urlopen(urllib.request.Request(make.replace("https", "http"), method="PUT")).close()
    p = serve("s3.yml")
    try:
        subprocess.run([sys.executable, here / "registry_push.py"], check=True, stdout=subprocess.DEVNULL)
        print("\n######## the registry on a (simulated) S3 bucket")
        r, _ = ask("GET", f"/v2/larkspur/blobs/{digest(b'installer bytes')}")
        where = r.getheader("Location")
        print("  following it:", urllib.request.urlopen(where).read())
        stamp = datetime.strptime(where.split("X-Amz-Date=")[1][:16], "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
        ours = presign("GET", "127.0.0.1:46218", where.split("/", 3)[3].split("?")[0], "AKIDEXAMPLE", "not-a-secret", "us-east-1", stamp, 1200)
        print("  presign() gives the same signature:", ours[-64:] == where[-64:])
    finally:
        p.terminate(); m.terminate()
