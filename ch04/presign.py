"""Amazon's signed link (Signature Version 4, in the query string), standard library only."""
import hashlib, hmac
from urllib.parse import quote, urlencode


def mac(key: bytes, text: str) -> bytes:
    return hmac.new(key, text.encode(), hashlib.sha256).digest()


def presign(method, host, name, key_id, secret, region, now, seconds, **more):
    day, stamp = now.strftime("%Y%m%d"), now.strftime("%Y%m%dT%H%M%SZ")
    scope = f"{day}/{region}/s3/aws4_request"
    fields = {
        "X-Amz-Algorithm": "AWS4-HMAC-SHA256",
        "X-Amz-Credential": f"{key_id}/{scope}",
        "X-Amz-Date": stamp,
        "X-Amz-Expires": seconds,
        "X-Amz-SignedHeaders": "host",
        **more,
    }
    query = urlencode(sorted(fields.items()), quote_via=quote, safe="")
    request = "\n".join([method, "/" + quote(name), query,
                         f"host:{host}", "", "host", "UNSIGNED-PAYLOAD"])
    digest = hashlib.sha256(request.encode()).hexdigest()
    message = "\n".join(["AWS4-HMAC-SHA256", stamp, scope, digest])
    key = mac(mac(mac(mac(f"AWS4{secret}".encode(), day), region), "s3"), "aws4_request")
    return f"https://{host}/{quote(name)}?{query}&X-Amz-Signature={mac(key, message).hex()}"
