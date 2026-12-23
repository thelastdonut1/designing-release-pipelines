"""Where Larkspur keeps its channel: outside the package, so that one file can serve every audience.

The choice is one word in a file of its own in the user's settings folder. The program writes it when somebody
ticks "Get beta versions" and reads it before each check for updates. The installer never touches it.
"""
import os
import sys
import tempfile
from pathlib import Path

from channels import Channel, publish


def settings_folder():
    """The usual place for a user's settings on each system."""
    if sys.platform == "win32":
        return Path(os.environ["APPDATA"]) / "Larkspur"
    if sys.platform == "darwin":
        return Path.home() / "Library/Application Support/Larkspur"
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "larkspur"


def channel(settings):
    """The channel this copy follows. No file, or a word we don't know, means stable."""
    try:
        chosen = (settings / "channel.txt").read_text(encoding="utf-8").strip()
    except (OSError, ValueError):
        return "stable"
    return chosen if chosen in ("stable", "beta") else "stable"


def choose(settings, name):
    settings.mkdir(parents=True, exist_ok=True)
    (settings / "channel.txt").write_text(name, encoding="utf-8")


def number(version):
    return [int(part) for part in version.split(".")]


def ask(shelf, settings, installed):
    """What a copy does once a day. The shelf stands in for the publisher's server."""
    name = channel(settings)
    offered = Channel(shelf, name).now()["version"]
    newer = number(offered) > number(installed)
    return f"asks {name + '.json':12} {'and is offered ' + offered if newer else f'and stays on {installed}'}"


def main():
    with tempfile.TemporaryDirectory() as folder:
        shelf, customer, tester = (Path(folder) / name for name in ("shelf", "customer", "tester"))
        beta, stable = Channel(shelf, "beta"), Channel(shelf, "stable")
        publish(shelf, "2.5.0")
        publish(shelf, "2.6.0")
        choose(tester, "beta")
        beta.move("2.5.0", seen=0, day="2026-03-02")
        stable.move("2.5.0", seen=0, day="2026-03-16")
        beta.move("2.6.0", seen=1, day="2026-03-23")
        print("2.5.0 went to beta, then to stable. 2.6.0 is in beta")
        print("  a customer who chose nothing   ", ask(shelf, customer, "2.5.0"))
        print("  a tester with the same file    ", ask(shelf, tester, "2.5.0"))
        choose(tester, "stable")
        print("  the tester, after leaving beta ", ask(shelf, tester, "2.6.0"))


if __name__ == "__main__":
    main()
