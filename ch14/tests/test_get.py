"""What the customer's side refuses. Each test first shows that it takes the good case."""
import email.utils
import http.server
import json
import threading
import time
import unittest

from practice import INDEX, new_practice

from pipeline.bucket import Server
from pipeline.client import asked_to_wait, fetch, public_index
from pipeline.common import Stop, platform_name, sha256, to_json


class TamperTest(unittest.TestCase):
    def setUp(self):
        """2.4.0 and 2.4.1 are released, and the customer has 2.4.1. Trouble starts."""
        self.practice = new_practice(self)
        for version in ("2.4.0", "2.4.1"):
            self.practice.commit(version)
            self.practice.pipeline("release", version)
        self.assertIn("larkspur 2.4.1 (", self.practice.pipeline("get", "beta"))
        self.old, self.new = (self.practice.index()["releases"][version]["prefix"]
                              for version in ("2.4.0", "2.4.1"))
        self.zip = f"larkspur-2.4.1-{platform_name()}.zip"
        self.before = self.on_disk()

    def on_disk(self) -> dict:
        folder = self.practice.work / "customer"
        return {path.name: path.read_bytes() for path in folder.iterdir()}

    def stored(self, key: str) -> bytes:
        return self.practice.store.newest(key)[1]

    def overwrite(self, key: str, data: bytes) -> None:
        """What someone who controls the bucket's disk can do: go around its rules."""
        number, _ = self.practice.store.newest(key)
        (self.practice.store.folder(key) / str(number)).write_bytes(data)

    def assert_refused(self, reason: str) -> None:
        output = self.practice.pipeline("get", "beta", code=1)
        self.assertRegex(output, f"^STOPPED  .*{reason}")
        self.assertEqual(self.on_disk(), self.before, "the installed copy is as it was")

    def test_a_flipped_byte(self):
        data = bytearray(self.stored(self.new + self.zip))
        data[len(data) // 2] ^= 1
        self.overwrite(self.new + self.zip, bytes(data))
        self.assert_refused("is not the released file")

    def test_a_swapped_file(self):
        """Our own 2.4.0, which runs and is signed, under the name of 2.4.1."""
        self.overwrite(self.new + self.zip,
                       self.stored(self.old + self.zip.replace("2.4.1", "2.4.0")))
        self.assert_refused("(is not the released file|sent more than)")

    def test_a_swapped_file_with_a_manifest_to_match(self):
        """The careful attacker replaces the hash as well."""
        manifest = json.loads(self.stored(self.new + "manifest.json"))
        entry = next(entry for entry in manifest["files"] if entry["name"] == self.zip)
        entry.update(size=4, sha256=sha256(b"evil"))
        self.overwrite(self.new + self.zip, b"evil")
        self.overwrite(self.new + "manifest.json", to_json(manifest))
        self.assert_refused("not signed by the key that we trust")

    def test_a_wrong_key(self):
        """Everything fits together, and somebody else signed all of it."""
        other = new_practice(self, "2.4.1")
        other.pipeline("release", "2.4.1")
        self.assertIn("larkspur 2.4.1 (", other.pipeline("get", "beta"))    # their key
        theirs = other.index()["releases"]["2.4.1"]["prefix"]
        for name in (self.zip, "manifest.json", "manifest.json.sig"):
            self.overwrite(self.new + name, other.store.newest(theirs + name)[1])
        self.assert_refused("not signed by the key that we trust")

    def test_an_old_manifest(self):
        """2.4.0 is genuine and signed by us. This customer has something newer."""
        index = self.stored(INDEX)
        self.overwrite(INDEX, index.replace(b'"beta": "2.4.1"', b'"beta": "2.4.0"'))
        self.assert_refused("beta offers 2.4.0, and the newer 2.4.1 is installed")
        elsewhere = str(self.practice.work / "elsewhere")
        fresh = self.practice.pipeline("get", "beta", "--into", elsewhere)
        self.assertIn("larkspur 2.4.0 (", fresh)        # who has nothing yet can't tell

    def test_an_old_manifest_under_the_new_name(self):
        for name in ("manifest.json", "manifest.json.sig"):
            self.overwrite(self.new + name, self.stored(self.old + name))
        self.assert_refused("asked for larkspur 2.4.1, and got .* larkspur 2.4.0")


class BadServerTest(unittest.TestCase):
    def serve(self, answer) -> str:
        class Handler(http.server.BaseHTTPRequestHandler):
            do_GET = answer

            def log_message(self, *_) -> None:
                pass
        server = Server(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, args=(0.05,), daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return f"http://127.0.0.1:{server.server_port}/file"

    def assert_gives_up_after_a_second(self, answer) -> None:
        started = time.monotonic()
        with self.assertRaisesRegex(Stop, "not complete in 1 seconds"):
            fetch(self.serve(answer), seconds=1)
        self.assertLess(time.monotonic() - started, 3)

    def test_busy_for_a_second(self):
        asked = []

        def answer(self):
            asked.append(time.monotonic())
            self.send_response(503 if len(asked) == 1 else 200)
            self.send_header("Retry-After", "1")
            self.end_headers()
            self.wfile.write(b"here it is")
        self.assertEqual(fetch(self.serve(answer), seconds=10), b"here it is")
        self.assertGreaterEqual(asked[1] - asked[0], 1)

    def test_busy_until_a_date(self):
        date = email.utils.formatdate(time.time() + 60, usegmt=True)
        self.assertAlmostEqual(asked_to_wait(date), 60, delta=2)
        odd = [asked_to_wait(value) for value in (None, "", "soon", "-7")]
        self.assertEqual(odd, [5, 5, 5, 5])

    def test_busy_for_an_hour(self):
        def answer(self):
            self.send_response(503)
            self.send_header("Retry-After", "3600")
            self.end_headers()
        with self.assertRaisesRegex(Stop, "busy for 3600 more seconds"):
            fetch(self.serve(answer), seconds=10)

    def test_one_byte_at_a_time(self):
        def answer(self):
            self.send_response(200)
            self.end_headers()
            try:
                while True:
                    self.wfile.write(b".")
                    time.sleep(0.1)
            except OSError:
                pass                    # the customer hung up
        self.assert_gives_up_after_a_second(answer)

    def test_headers_one_byte_at_a_time(self):
        def answer(self):
            try:
                for byte in b"HTTP/1.1 200 OK\r\nX-Padding: " + b"." * 600:
                    self.wfile.write(bytes([byte]))
                    time.sleep(0.1)
            except OSError:
                pass
        self.assert_gives_up_after_a_second(answer)

    def test_not_a_word(self):
        self.assert_gives_up_after_a_second(lambda self: time.sleep(5))

    def test_bytes_without_end(self):
        def answer(self):
            self.send_response(200)
            self.end_headers()
            try:
                while True:
                    self.wfile.write(b"x" * 65536)
            except OSError:
                pass
        with self.assertRaisesRegex(Stop, "more than the 1000 bytes"):
            fetch(self.serve(answer), limit=1000)

    def test_a_page_to_sign_in_on(self):
        """Something in between answers for the bucket, and says 200."""
        def answer(self):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"<html>Please sign in to continue</html>")
        with self.assertRaisesRegex(Stop, "for index.json is something else"):
            public_index(self.serve(answer).removesuffix("/file"))


if __name__ == "__main__":
    unittest.main()
