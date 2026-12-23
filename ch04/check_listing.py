"""Compare console_view() with an S3 listing. Needs: pip install 'moto[server,s3]' boto3"""
import random
import boto3
from moto import mock_aws
from console_view import console_view

with mock_aws():
    s3 = boto3.client("s3", region_name="us-east-1", aws_access_key_id="x", aws_secret_access_key="x")
    s3.create_bucket(Bucket="larkspur-test")
    rng, names = random.Random(4), set()
    while len(names) < 120:
        names.add("/".join(rng.choices(["a", "b", "2.4.1", "x y"], k=rng.randint(1, 4))))
    for n in names:
        s3.put_object(Bucket="larkspur-test", Key=n, Body=b"")
    same = 0
    prefixes = ["", "a/", "b/", "2.4.1/", "a/b/", "a", "x y/2.4.1/", "2."]
    for p in prefixes:
        r = s3.list_objects_v2(Bucket="larkspur-test", Prefix=p, Delimiter="/")
        theirs = sorted(c["Prefix"][len(p):] for c in r.get("CommonPrefixes", [])) + sorted(o["Key"][len(p):] for o in r.get("Contents", []))
        same += theirs == console_view(names, p)
    print(f"{same} of {len(prefixes)} listings the same; both kinds under one name:",
          sum(n in names and any(m.startswith(n + '/') for m in names) for n in names))
