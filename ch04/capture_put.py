"""Print the upload request that Amazon's library builds, without sending it."""
import sys
from datetime import datetime, timezone
from unittest import mock
from urllib.parse import urlsplit
import botocore.auth, botocore.session
from botocore.awsrequest import AWSResponse
from botocore.config import Config

KEY_ID, SECRET = "AKIAIOSFODNN7EXAMPLE", "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY"   # from Amazon's docs
NOW = datetime(2026, 1, 15, 12, 0, 0, tzinfo=timezone.utc)


class Raw:
    def stream(self, *a, **k): yield b""


def show(request, **_):
    url = urlsplit(request.url)
    print(f"{request.method} {url.path}{'?' + url.query if url.query else ''} HTTP/1.1")
    print("Host:", url.netloc)
    for k, v in request.headers.items():
        print(f"{k}: {v.decode() if isinstance(v, bytes) else v}")
    print(); print(request.body if isinstance(request.body, bytes) else request.body.read())
    return AWSResponse(request.url, 200, {}, Raw())


def capture(token=None, **config):
    client = botocore.session.get_session().create_client(
        "s3", region_name="us-east-2", aws_access_key_id=KEY_ID, aws_secret_access_key=SECRET,
        aws_session_token=token, config=Config(signature_version="s3v4", **config))
    client.meta.events.register("before-send.s3.PutObject", show)
    with mock.patch.object(botocore.auth, "get_current_datetime", lambda *a, **k: NOW.replace(tzinfo=None)):
        client.put_object(Bucket="larkspur-releases", Key="larkspur/2.4.1/setup.exe",
                          Body=b"installer bytes", IfNoneMatch="*")


print("--- the library's defaults"); capture()
print("--- the settings uv's uploader uses, with temporary keys")
capture(token="IQoJb3JpZ2luX2VjEXAMPLE", s3={"payload_signing_enabled": True}, request_checksum_calculation="when_required")
