"""A stand-in for Larkspur, small enough to build in a minute."""
import json, sys, zipfile

print("larkspur 2.4.1", json.dumps({"python": sys.version.split()[0], "zip": zipfile.ZIP_DEFLATED}))
