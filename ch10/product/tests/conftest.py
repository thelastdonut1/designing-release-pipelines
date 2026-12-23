import hashlib, os
import pytest


@pytest.fixture(scope="session", autouse=True)
def which_bytes(record_testsuite_property):
    with open(os.environ["PRODUCT"], "rb") as product:
        digest = hashlib.sha256(product.read()).hexdigest()
    record_testsuite_property("product-sha256", digest)
