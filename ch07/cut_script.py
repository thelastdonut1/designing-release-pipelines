"""curl | sh, with the connection cut at every possible byte. Needs a POSIX shell (Linux, macOS, WSL).

HOME points at a private folder for every run, so the worst that a cut-off command can delete is that folder.
"""
import os, shutil, subprocess, tempfile
from collections import Counter
from pathlib import Path

STEPS = """mkdir -p $HOME/.larkspur/bin
echo 'echo larkspur 2.4.1' > $HOME/.larkspur/bin/larkspur
chmod +x $HOME/.larkspur/bin/larkspur
rm -rf $HOME/.larkspur/old-versions
echo 'export PATH=$PATH:$HOME/.larkspur/bin' >> $HOME/.profile
"""
FLAT = "set -eu\n" + STEPS
WRAPPED = "set -eu\nmain() {\n" + STEPS + "}\nmain\n"


def outcome(home: Path) -> str:
    app, profile = home / ".larkspur", home / ".profile"
    if not (app / "settings").exists():
        return "customer's settings deleted"
    done = [(app / "bin/larkspur").exists() and os.access(app / "bin/larkspur", os.X_OK),
            not (app / "old-versions").exists(), profile.exists() and profile.read_text().endswith("/bin\n")]
    if all(done):
        return "installed"
    return "nothing happened" if not (app / "bin").exists() and not any(done) else "partly installed"


def survey(script: str) -> Counter:
    results = Counter()
    for cut in range(len(script) + 1):
        home = Path(tempfile.mkdtemp()) / "home"
        (home / ".larkspur/old-versions").mkdir(parents=True)
        (home / ".larkspur/settings").write_text("theme=dark\n")
        subprocess.run(["sh"], input=script[:cut], text=True, capture_output=True, cwd=home,
                       env={"PATH": "/usr/bin:/bin", "HOME": str(home)})
        results[outcome(home)] += 1
        shutil.rmtree(home.parent, ignore_errors=True)
    return results


if __name__ == "__main__":
    flat, wrapped = survey(FLAT), survey(WRAPPED)
    print(f"{'connection cut at every byte':34}{'as written':>12}{'in a function':>16}")
    for name in ("nothing happened", "partly installed", "customer's settings deleted", "installed"):
        print(f"{name:34}{flat[name]:12}{wrapped[name]:16}")
