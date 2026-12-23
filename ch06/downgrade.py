"""Go back one version and lose data, without a single error message."""
import json
import tempfile
from pathlib import Path


def larkspur_2_4(path):
    """2.4 knows one folder. It reads what it understands and saves what it knows on exit."""
    saved = json.loads(path.read_text()) if path.exists() else {}
    state = {"folder": saved.get("folder", "Documents"), "theme": saved.get("theme", "light")}
    path.write_text(json.dumps(state))
    return state


def larkspur_2_5(path, add=()):
    """2.5 allows several folders, so on its first start it converts the old setting to a list."""
    saved = json.loads(path.read_text())
    if "folders" not in saved:
        saved["folders"] = [saved.pop("folder")]
    saved["folders"] += add
    path.write_text(json.dumps(saved))
    return saved


def main():
    with tempfile.TemporaryDirectory() as home:
        file = Path(home) / "settings.json"
        file.write_text(json.dumps({"folder": "Projects", "theme": "dark"}))
        print("2.4.1", larkspur_2_4(file))
        print("2.5.0", larkspur_2_5(file, add=["Archive", "Clients"]))
        print("2.4.1", larkspur_2_4(file))
        print("2.5.1", larkspur_2_5(file))


if __name__ == "__main__":
    main()
