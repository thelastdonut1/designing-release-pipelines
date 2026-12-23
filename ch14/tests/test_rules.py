"""The bucket's rules, and what the build, the parts list and the manifest promise."""
import json
import os
import re
import shutil
import time
import unittest
import zipfile
from pathlib import Path

from practice import new_practice

from pipeline import describe, manifest, promote
from pipeline.bucket import INDEX, serve
from pipeline.client import Bucket, send
from pipeline.common import Stop, git, sha256, to_json

# The schema/ folder of a clone of github.com/CycloneDX/specification
SCHEMAS = os.environ.get("CYCLONEDX_SCHEMAS")


class BucketTest(unittest.TestCase):
    def setUp(self):
        practice = new_practice(self)
        server = serve(practice.work / "bucket")
        self.url, secret = server.__enter__()
        self.addCleanup(server.__exit__, None, None, None)
        self.owner = Bucket(self.url, secret)
        self.new = {"If-None-Match": "*"}

    def status(self, method: str, url: str, body=None, headers=None) -> int:
        return send(method, url, body, headers)[0]

    def test_a_link_is_good_for_one_kind_of_request_on_one_file_for_a_while(self):
        self.owner.create("releases/a", b"a")
        link = self.owner.link("GET", "releases/a", seconds=1)
        self.assertEqual(self.status("GET", link), 200)
        self.assertEqual(self.status("GET", f"{self.url}/releases/a"), 403)
        self.assertEqual(self.status("PUT", link, b"b", self.new), 403)
        self.assertEqual(self.status("GET", link.replace("/a?", "/b?")), 403)
        self.assertEqual(self.status("GET", re.sub("expires=", "expires=9", link)), 403)
        time.sleep(1.1)
        self.assertEqual(self.status("GET", link), 403)

    def test_strangers_see_a_release_when_the_index_names_it(self):
        for key in ("releases/2.4.1/x/file", "releases/2.4.1/y/file"):
            self.owner.create(key, b"content")
            self.assertEqual(self.status("GET", f"{self.url}/{key}"), 403)
        release = {"prefix": "releases/2.4.1/x/"}
        self.owner.create(INDEX, to_json({"releases": {"2.4.1": release}}))
        self.assertEqual(self.status("GET", f"{self.url}/releases/2.4.1/x/file"), 200)
        self.assertEqual(self.status("GET", f"{self.url}/releases/2.4.1/y/file"), 403)

    def test_nothing_is_overwritten_by_accident_or_on_purpose(self):
        self.owner.create("evidence/log", b"first")
        self.owner.create("evidence/log", b"first")             # a repeat is fine
        with self.assertRaisesRegex(Stop, "with different bytes"):
            self.owner.create("evidence/log", b"second")
        link = self.owner.link("PUT", "evidence/log")
        self.assertEqual(self.status("PUT", link, b"second"), 403)      # no condition
        as_read = {"If-Match": f'"{sha256(b"first")}"'}                 # index only
        self.assertEqual(self.status("PUT", link, b"second", as_read), 403)

    def test_the_index_changes_only_over_the_version_that_was_read(self):
        self.owner.create(INDEX, b"{}")
        link, old = self.owner.link("PUT", INDEX), {"If-Match": f'"{sha256(b"{}")}"'}
        self.assertEqual(self.status("PUT", link, b'{"n": 1}', old), 200)
        self.assertEqual(self.status("PUT", link, b'{"n": 2}', old), 412)

    def test_channels_only_move_forward_and_an_old_line_has_its_own(self):
        numbers = ("2.9.0", "2.9.1", "2.10.0", "2.10.1")
        releases = {number: {"prefix": f"releases/{number}/"} for number in numbers}
        self.owner.create(INDEX, to_json({"channels": {}, "releases": releases, "moves": []}))
        promote.perform(self.owner, "2.9.0")
        promote.perform(self.owner, "2.10.1")
        for _ in range(2):                                      # a repeat changes nothing
            said = promote.perform(self.owner, "2.9.1")         # a fix for the old line
            self.assertEqual(said, "stable is 2.10.1, and 2.9 is 2.9.1")
        for number, reason in (("2.9.0", "don't go back"), ("2.10.0", "don't go back"),
                               ("2.11.0", "is not published")):
            with self.assertRaisesRegex(Stop, reason):
                promote.perform(self.owner, number)
        index = self.owner.index()[0]
        self.assertEqual(index["channels"],
                         {"2.9": "2.9.1", "2.10": "2.10.1", "stable": "2.10.1"})
        self.assertEqual(len(index["moves"]), 5)

    def test_even_the_owner_cannot_delete_evidence(self):
        for key, answer, after in (("evidence/log", 403, 200), ("releases/2/x", 200, 404)):
            self.owner.create(key, b"x")
            self.assertEqual(self.status("DELETE", self.owner.link("DELETE", key)), answer)
            self.assertEqual(self.owner.request("GET", key)[0], after)


class BuildTest(unittest.TestCase):
    def files(self, practice) -> Path:
        return practice.work / "runs" / "2.4.1" / "files"

    def test_the_same_commit_and_build_number_give_the_same_zip(self):
        practice, zips = new_practice(self, "2.4.1"), []
        for umask in (0o022, 0o077):
            os.umask(umask)
            practice.pipeline("release", "2.4.1", "--until", "build", "--build", "42")
            zips += [path.read_bytes() for path in self.files(practice).glob("*.zip")]
            shutil.rmtree(practice.work / "runs")
            time.sleep(2)                           # zip dates count in two seconds
        os.umask(0o022)
        self.assertEqual(len(zips), 2)
        self.assertEqual(sha256(zips[0]), sha256(zips[1]))

    def test_check_refuses_what_should_not_become_a_release(self):
        practice = new_practice(self, "2.4.1")
        practice.pipeline("release", "2.4.1", "--until", "check")
        self.assertIn("no tag v2.4.2", practice.pipeline("release", "2.4.2", code=1))
        git(practice.folder, "config", "status.showUntrackedFiles", "no")   # hides nothing
        stray = practice.folder / "larkspur" / "forgotten.py"
        stray.touch()
        self.assertIn("not committed", practice.pipeline("release", "2.4.1", code=1))
        stray.unlink()
        practice.pipeline("release", "2.4.1")
        practice.commit("2.4.1", "changed my mind")
        self.assertIn("is now", practice.pipeline("release", "2.4.1", code=1))
        shutil.rmtree(practice.work / "runs")
        self.assertIn("is taken by", practice.pipeline("release", "2.4.1", code=1))

    def test_a_report_that_somebody_edits_in_the_middle_of_a_release(self):
        """The manifest has its hash by then, and the archive is for good."""
        practice = new_practice(self, "2.4.1")
        for step in ("sign", "publish"):
            said = practice.pipeline("release", "2.4.1", trouble=f"edit:{step}", code=1)
            self.assertRegex(said, r"test\.json is not the file that test made")
            self.assertEqual(practice.store.newest(INDEX)[0], step == "publish")
            self.assertFalse(list((practice.work / "bucket").glob("evidence*")))
            shutil.rmtree(practice.work / "runs")
            shutil.rmtree(practice.work / "bucket", ignore_errors=True)

    def test_a_file_that_belongs_to_no_part_stops_the_release(self):
        practice = new_practice(self, "2.4.1")
        practice.pipeline("release", "2.4.1", "--until", "describe")
        program = next(self.files(practice).glob("*.zip"))
        self.assertEqual(describe.parts_in(program)[1], set())
        with zipfile.ZipFile(program, "a") as z:
            z.writestr("copied_from_a_forum.py", "")
        self.assertEqual(describe.parts_in(program)[1], {"copied_from_a_forum.py"})

    @unittest.skipUnless(SCHEMAS, "needs CYCLONEDX_SCHEMAS and jsonschema")
    def test_the_parts_list_fits_the_official_schema(self):
        import jsonschema
        import referencing
        practice = new_practice(self, "2.4.1")
        practice.pipeline("release", "2.4.1", "--until", "describe")
        sbom = json.loads(next(self.files(practice).glob("*.cdx.json")).read_bytes())
        whole, *parts = (json.loads(Path(SCHEMAS, f"{name}.schema.json").read_bytes())
                         for name in ("bom-1.7", "spdx", "jsf-0.82", "cryptography-defs"))
        registry = referencing.Registry().with_resources(
            [(part["$id"], referencing.Resource.from_contents(part)) for part in parts])
        check = jsonschema.Draft7Validator(whole, registry=registry)
        self.assertEqual(list(check.iter_errors(sbom)), [])
        sbom["components"][0].pop("name")
        self.assertNotEqual(list(check.iter_errors(sbom)), [])

    def test_three_platforms_become_one_manifest_or_none(self):
        """What the workflow does after its three build jobs."""
        practice = new_practice(self, "2.4.1")
        practice.pipeline("release", "2.4.1", "--until", "describe", "--build", "42")
        folder = self.files(practice)
        built = json.loads(next(folder.glob("*.build.json")).read_bytes())
        here, platforms = built["platform"], ["linux-x64", "macos-arm64", "win-x64"]
        ours = {path.name: path.read_bytes() for path in folder.iterdir()}
        for name, data in ours.items():             # pretend: copy, and edit what it says
            (folder / name).unlink()
            for platform in platforms:
                (folder / name.replace(here, platform)).write_bytes(
                    data.replace(here.encode(), platform.encode())
                    if name.endswith(".build.json") else data)

        def make(build: str) -> bytes:
            return manifest.make(folder, "2.4.1", built["commit"], build, platforms)
        ours = json.loads(make("42"))
        self.assertEqual((len(ours["files"]), len(ours["private"])), (9, 3))
        with self.assertRaisesRegex(Stop, "say that they are 2.4.1 .* 42 linux-x64"):
            make("43")
        windows = folder / "larkspur-2.4.1-win-x64.zip"
        windows.write_bytes(b"built again after the tests")
        with self.assertRaisesRegex(Stop, "win-x64 zip is not the one"):
            make("42")
        windows.unlink()
        with self.assertRaisesRegex(Stop, r"missing: \['larkspur-2.4.1-win-x64.zip'\]"):
            make("42")


if __name__ == "__main__":
    unittest.main()
