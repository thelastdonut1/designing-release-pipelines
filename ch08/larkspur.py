"""The simplest program that updates itself. Run it through try_simplest.py."""
import json, subprocess, sys, urllib.request
from pathlib import Path

VERSION = "2.4.1"
SITE = "http://localhost:8421"


def fetch(name: str) -> bytes:
    with urllib.request.urlopen(f"{SITE}/{name}") as reply:
        return reply.read()


def update() -> None:
    latest = json.loads(fetch("latest.json"))
    if latest["version"] == VERSION:
        return
    Path(__file__).write_bytes(fetch(latest["file"]))                # overwrite ourselves
    sys.exit(subprocess.run([sys.executable, __file__]).returncode)  # and start again


print("Larkspur", VERSION, flush=True)
update()
