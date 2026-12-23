"""Larkspur, a made-up desktop program with two real libraries, so that there is something to bundle."""
import sys, time
import requests
from PIL import Image, features

__version__ = "2.4.1"

if sys.argv[1:] == ["wait"]:
    print("waiting", flush=True)
    time.sleep(600)
Image.new("RGB", (8, 8), "purple")
print(f"larkspur {__version__} with requests {requests.__version__} and webp {features.version('webp')}")
