"""Ask the installed parts what they really run on. Run it with the Python in out/env, after make_release.py."""
from cryptography.hazmat.backends.openssl import backend
from PIL import features

print(backend.openssl_version_text())
print("fribidi", features.version("fribidi"))
try:
    print(sorted({line.split()[-1] for line in open("/proc/self/maps") if "fribidi" in line}))   # Linux only
except OSError:
    pass
