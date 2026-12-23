"""Attack the reference client of The Update Framework. Needs: pip install tuf cryptography"""
import itertools, re, tempfile
from datetime import UTC, datetime, timedelta

from securesystemslib.signer import CryptoSigner
from tuf.api.exceptions import DownloadError, DownloadHTTPError, RepositoryError
from tuf.api.metadata import (DelegatedRole, Delegations, Key, Metadata, MetaFile, Root, Snapshot,
                              TargetFile, Targets, Timestamp)
from tuf.ngclient import Updater
from tuf.ngclient.fetcher import FetcherInterface

NOW = datetime.now(UTC).replace(microsecond=0)
DAY = timedelta(days=1)


class Publisher:
    """Four roles. Two people must sign releases. The timestamp is signed by a machine, for 7 days."""

    def __init__(self) -> None:
        new = CryptoSigner.generate_ed25519
        self.keys = {"root": [new(), new(), new()], "targets": [new(), new()],
                     "snapshot": [new()], "timestamp": [new()]}
        self.web: dict[str, bytes] = {}              # what a mirror would hold, by file name
        self.number = 0
        root = Root(expires=NOW + 365 * DAY)
        for role, signers in self.keys.items():
            for signer in signers:
                root.add_key(signer.public_key, role)
        root.roles["root"].threshold = root.roles["targets"].threshold = 2
        self.root = self.sign(root, "root")

    def sign(self, signed, role: str, signers=None) -> bytes:
        document = Metadata(signed)
        for signer in signers or self.keys[role]:
            document.sign(signer, append=True)
        return document.to_bytes()

    def release(self, files: dict[str, bytes], signed_on: datetime, target_signers=None) -> dict[str, bytes]:
        """Sign a new set of files. Returns everything on the mirror, as it is at this moment."""
        self.number += 1
        n, month = self.number, signed_on + 30 * DAY
        targets = Targets(version=n, expires=month)
        for name, data in files.items():
            targets.targets[name] = TargetFile.from_data(name, data)
            self.web[f"{targets.targets[name].hashes['sha256']}.{name}"] = data
        self.web[f"{n}.targets.json"] = self.sign(targets, "targets", target_signers)
        snapshot = Snapshot(version=n, expires=month, meta={"targets.json": MetaFile(n)})
        self.web[f"{n}.snapshot.json"] = self.sign(snapshot, "snapshot")
        timestamp = Timestamp(version=n, expires=signed_on + 7 * DAY, snapshot_meta=MetaFile(n))
        self.web["timestamp.json"] = self.sign(timestamp, "timestamp")
        return dict(self.web)


class Mirror(FetcherInterface):
    """Answers requests from a dictionary, so it can say anything the attacker likes."""

    def __init__(self, files: dict) -> None:
        self.files = files

    def _fetch(self, url: str):
        name = url.rsplit("/", 1)[1]
        if name not in self.files:
            raise DownloadHTTPError(f"no {name}", 404)
        data = self.files[name]
        return iter([data]) if isinstance(data, bytes) else data


class Customer:
    def __init__(self, root: bytes) -> None:
        self.root, self.folder = root, tempfile.TemporaryDirectory()

    def update(self, mirror: dict) -> str:
        client = Updater(self.folder.name, "http://mirror/", self.folder.name, "http://mirror/",
                         fetcher=Mirror(mirror), bootstrap=self.root)
        try:
            client.refresh()
            target = client.get_targetinfo("larkspur.zip")
            return "installs " + open(client.download_target(target)).read()
        except (RepositoryError, DownloadError) as error:
            text = re.sub(r"[0-9a-f]{64}", lambda hash: hash[0][:8] + "...", str(error).splitlines()[0])
            return f"{type(error).__name__}\n{'':23}{text}"


def files(version: str, plugin: str) -> dict[str, bytes]:
    return {"larkspur.zip": f"Larkspur {version}".encode(), "plugin.zip": f"plugin {plugin}".encode()}


ours = Publisher()
last_month = ours.release(files("2.4.0", "1.0"), NOW - 20 * DAY)
last_week = ours.release(files("2.4.1", "1.1"), NOW - 3 * DAY)
today = ours.release(files("2.4.2", "1.2"), NOW)
file_name = next(name for name in today if name.endswith("larkspur.zip") and today[name] == b"Larkspur 2.4.2")


def report(attack: str, mirror: dict, seen_before: dict | None = None) -> None:
    customer = Customer(ours.root)
    if seen_before:
        customer.update(seen_before)
    print(f"{attack:22} {customer.update(mirror)}")


report("nothing wrong", today)
report("freeze", last_month)
report("rollback", last_week, seen_before=today)
report("mix and match", {**today, "3.targets.json": today["2.targets.json"]})
report("swapped file", {**today, file_name: b"Larkspur 6.6.6"})
report("endless timestamp", {**today, "timestamp.json": itertools.repeat(b"x" * 1024)})
report("endless file", {**today, file_name: itertools.repeat(b"x" * 1024)})
report("one key of two stolen", ours.release(files("6.6.6", "6.6"), NOW, ours.keys["targets"][:1]))
