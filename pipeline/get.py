"""Get: the customer's side. Fetches a release, checks it, installs it and runs it.

Takes in:       the bucket's address, a channel, and the public key that the customer has.
Leaves behind:  the zip in the customer's folder, and installed.json pointing at it.
Run again:      it fetches and installs the same file again.

Nothing that comes from the bucket is believed until the signature fits. The key for that
can't come from the bucket too. A real product carries it inside the installed copy.
"""
import json
from pathlib import Path

from pipeline.client import fetch, public_index
from pipeline.common import Stop, ask_version, order, platform_name, replace_file, to_json
from pipeline.manifest import check_file
from pipeline.sign import open_signed


def perform(url: str, channel: str, public_key: bytes, folder: Path, seconds: int) -> str:
    index = public_index(url, seconds)
    if channel not in index["channels"]:
        raise Stop(f"there is no channel {channel}, only {list(index['channels'])}")
    version = index["channels"][channel]
    place = f"{url}/{index['releases'][version]['prefix']}"

    signed = fetch(place + "manifest.json", seconds=seconds)
    signature = fetch(place + "manifest.json.sig", limit=64, seconds=seconds)
    manifest = open_signed(signed, signature, public_key)
    if (manifest["product"], manifest["version"]) != ("larkspur", version):
        raise Stop(f"asked for larkspur {version}, and got a manifest for "
                   f"{manifest['product']} {manifest['version']}")

    pointer = folder / "installed.json"
    installed = json.loads(pointer.read_bytes())["version"] if pointer.exists() else None
    if installed and order(version) < order(installed):
        raise Stop(f"{channel} offers {version}, and the newer {installed} is installed")

    name = f"larkspur-{version}-{platform_name()}.zip"
    entry = next((entry for entry in manifest["files"] if entry["name"] == name), None)
    if entry is None:
        raise Stop(f"{version} has no file for {platform_name()}")
    program = fetch(place + name, limit=entry["size"], seconds=seconds)
    check_file(entry, program)

    folder.mkdir(parents=True, exist_ok=True)
    replace_file(folder / name, program)
    said = ask_version(folder / name)           # it has to run before the pointer moves
    replace_file(pointer, to_json(
        {"version": version, "file": name, "sha256": entry["sha256"]}))
    return f"installed {folder / name}\n{said}"
