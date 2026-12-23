"""Compare presign() with Amazon's own library. Needs: pip install botocore"""
import functools, random, string
from datetime import datetime, timezone
from unittest import mock
from urllib.parse import parse_qsl, urlsplit
import botocore, botocore.auth, botocore.session
from botocore.config import Config
from presign import presign

KEY_ID, SECRET = "AKIAIOSFODNN7EXAMPLE", "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY"   # from Amazon's docs
NOW = datetime(2026, 1, 15, 12, 0, 0, tzinfo=timezone.utc)
OPS = {"GET": "get_object", "PUT": "put_object", "DELETE": "delete_object", "HEAD": "head_object"}


@functools.lru_cache
def client(region, token):
    return botocore.session.get_session().create_client(
        "s3", region_name=region, aws_access_key_id=KEY_ID, aws_secret_access_key=SECRET,
        aws_session_token=token,
        config=Config(signature_version="s3v4", s3={"addressing_style": "virtual"}))


def both(method, name, region="us-east-2", seconds=900, token=None):
    with mock.patch.object(botocore.auth, "get_current_datetime", lambda *a, **k: NOW.replace(tzinfo=None)):
        theirs = client(region, token).generate_presigned_url(
            OPS[method], Params={"Bucket": "larkspur-releases", "Key": name}, ExpiresIn=seconds)
    more = {"X-Amz-Security-Token": token} if token else {}
    ours = presign(method, urlsplit(theirs).netloc, name, KEY_ID, SECRET, region, NOW, seconds, **more)
    return theirs, ours


if __name__ == "__main__":
    print("botocore", botocore.__version__)
    theirs, ours = both("GET", "larkspur/2.4.1/setup.exe")
    print("Amazon's library:", theirs.replace("&", "\n  &").replace("?", "\n  ?"))
    print("identical:", theirs == ours)
    rng = random.Random(4)
    letters = string.ascii_letters + string.digits + " +&=?#%~!*'()@:,;$[]{}<>|^`\"\\/._-" + "üé漢字"
    plain = same = with_token = same_signature = 0
    for n in range(1000):
        name = "larkspur/" + "".join(rng.choices(letters, k=rng.randint(1, 40)))
        method, region = rng.choice(list(OPS)), rng.choice(["us-east-2", "eu-central-1"])
        token = rng.choice([None, "IQoJb3JpZ2luX2VjE+/a==", "FwoGZXIvYXdzEBYaD/+="])
        theirs, ours = both(method, name, region, rng.choice([1, 60, 900, 604800]), token)
        if token is None:
            plain += 1; same += theirs == ours
        else:
            with_token += 1
            same_signature += sorted(parse_qsl(urlsplit(theirs).query)) == sorted(parse_qsl(urlsplit(ours).query))
    print(f"without a session token: {same} of {plain} links identical")
    print(f"with a session token: {same_signature} of {with_token} have the same fields and signature")
