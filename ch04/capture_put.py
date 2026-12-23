"""Print the request behind one upload command and the link behind one signing command, without sending anything.

Runs Amazon's own command-line tool inside this process, so it needs the tool as a Python package: `pip install awscli` is
version 1, `pip install git+https://github.com/aws/aws-cli@2.44.7` is version 2. The key is the example from Amazon's
documentation and the clock is stopped, so the signatures come out the same everywhere."""
import contextlib, io, os, sys, tempfile
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock
from urllib.parse import urlsplit

for name in [n for n in os.environ if n.startswith("AWS")]:
    del os.environ[name]
os.environ |= {"AWS_CONFIG_FILE": os.devnull, "AWS_SHARED_CREDENTIALS_FILE": os.devnull, "AWS_EC2_METADATA_DISABLED": "true",
               "AWS_ACCESS_KEY_ID": "AKIAIOSFODNN7EXAMPLE", "AWS_SECRET_ACCESS_KEY": "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY",
               "AWS_DEFAULT_REGION": "us-east-2", "AWS_PAGER": ""}
from awscli.clidriver import create_clidriver
from botocore import auth                                # the copy that the tool brings along, once the line above has run

NOW = datetime(2026, 1, 15, 12, 0, 0, tzinfo=timezone.utc)
HOUSEKEEPING = ("accept-encoding", "user-agent", "expect", "amz-sdk-invocation-id", "amz-sdk-request")


class Stopped(datetime):
    """Version 2 asks the clock this way, version 1 through a function of its own."""
    @classmethod
    def utcnow(cls): return NOW.replace(tzinfo=None)


class Raw:
    def stream(self, *args, **kwargs): yield b""


class Answer:
    """What the library gets instead of a reply from the network."""
    status_code, headers, raw, content = 200, {}, Raw(), b""
    def __init__(self, url): self.url = url


def show(request, **_):
    url = urlsplit(request.url)
    print(f"{request.method} {url.path} HTTP/1.1\nHost: {url.netloc}")
    left_out = []
    for name, value in request.headers.items():
        value = value.decode() if isinstance(value, bytes) else value
        if name.lower() in HOUSEKEEPING:
            left_out.append(name)
        else:
            print(f"{name}: {value}")
    print(); print(request.body.read().decode()); print("(left out:", ", ".join(left_out) + ")")
    return Answer(request.url)


def aws(*command, token=None):
    os.environ.pop("AWS_SESSION_TOKEN", None)
    if token:
        os.environ["AWS_SESSION_TOKEN"] = token
    driver = create_clidriver()
    driver.session.register("before-send.s3.PutObject", show)
    clock = (mock.patch.object(auth, "get_current_datetime", lambda *a, **k: NOW.replace(tzinfo=None))
             if hasattr(auth, "get_current_datetime") else mock.patch.object(auth.datetime, "datetime", Stopped))
    with clock:
        return driver.main(list(command))


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as home:
        os.chdir(home)
        Path("larkspur-2.4.1-setup.exe").write_bytes(b"installer bytes")
        print("--- one upload with a borrowed key")
        with contextlib.redirect_stderr(io.StringIO()):
            aws("s3api", "put-object", "--bucket", "larkspur-releases", "--if-none-match", "*",
                "--key", "releases/2.4.1/larkspur-2.4.1-setup.exe", "--body", "larkspur-2.4.1-setup.exe", token="IQoJb3JpZ2luX2VjEXAMPLE")
        link = ("s3", "presign", "s3://larkspur-releases/larkspur/2.4.1/setup.exe", "--expires-in", "900")
        print("--- a link\naws", *link)
        aws(*link)
        os.chdir(Path(sys.executable).anchor)
