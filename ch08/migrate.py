"""The program goes back to 2.4.1. Its settings do not, unless the new version leaves them alone."""
import json, subprocess, sys, tempfile
from pathlib import Path

import slots

READ = """import json, pathlib, sys
data = pathlib.Path(sys.argv[1])
settings = json.loads((data / "settings.json").read_text())
if settings["format"] != 1:
    sys.exit("2.4.1 reads settings format 1, found " + str(settings["format"]))
print("hello")
"""
CONVERT_IN_PLACE = """import json, pathlib, sys
data = pathlib.Path(sys.argv[1])
(data / "settings.json").write_text(json.dumps({"format": 2, "theme": {"name": "dark"}}))
import engine2                     # and then it crashes
"""
CONVERT_A_COPY = CONVERT_IN_PLACE.replace('"settings.json"', '"settings-2.json"')


def try_release(name: str, new_program: str) -> None:
    with tempfile.TemporaryDirectory() as folder:
        root, data = Path(folder, "app"), Path(folder, "data")
        root.mkdir(); data.mkdir()
        (data / "settings.json").write_text(json.dumps({"format": 1, "theme": "dark"}))

        def run(slot: Path) -> bool:
            done = subprocess.run([sys.executable, slot / "larkspur.py", data], capture_output=True, text=True)
            if done.returncode:
                print(f"   {slot.name}: {done.stderr.strip().splitlines()[-1]}")
            return done.returncode == 0

        slots.save(root, slots.FRESH)
        slots.prepare(root, "2.4.1", {"larkspur.py": READ.encode()})
        slots.prepare(root, "2.5.0", {"larkspur.py": new_program.encode()})
        slots.switch(root, "2.5.0")
        print(name)
        for _ in range(3):
            print("  ", slots.start(root, run))


try_release("2.5.0 converts the settings file", CONVERT_IN_PLACE)
try_release("2.5.0 converts a copy", CONVERT_A_COPY)
