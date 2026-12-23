import json, sys
from pathlib import Path

wanted = sys.argv[1].lower()
for path in sorted(Path("sboms").glob("larkspur-*.cdx.json")):
    for part in json.loads(path.read_text())["components"]:
        if part["name"].lower() == wanted:
            print(path.name, part["name"], part["version"])
