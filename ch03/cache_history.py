"""One commit, one cache key, two different programs. Uses real Conan 2 and a real compiler.

The steps are the ones many release workflows take: look for a cache under a key made from the
operating system and a hash of the file that lists the dependencies; if it is there, use it; if not,
resolve everything afresh and save the result. Between the two builds, a new revision of the
recipe for squeeze/1.0 appears upstream. The version number stays 1.0.
"""
import hashlib, json, os, platform, shutil, subprocess, tempfile
from pathlib import Path

RECIPE = '''from conan import ConanFile
from conan.tools.files import save

class Squeeze(ConanFile):
    name = "squeeze"
    package_type = "header-library"

    def package(self):
        save(self, self.package_folder + "/include/squeeze.h", "#define MAX_RUN %d\\n")
'''
PROGRAM = '#include <squeeze.h>\n#include <stdio.h>\nint main(void) { printf("%d\\n", MAX_RUN); return 0; }\n'


def conan(home: Path, *args) -> str:
    env = dict(os.environ, CONAN_HOME=str(home))
    r = subprocess.run(["conan", *map(str, args)], env=env, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(r.stderr)
    return r.stdout


def publish(index: Path, max_run: int) -> None:
    folder = index / "recipes" / "squeeze"
    (folder / "all").mkdir(parents=True, exist_ok=True)
    (folder / "config.yml").write_text('versions:\n  "1.0":\n    folder: all\n')
    (folder / "all" / "conanfile.py").write_text(RECIPE % max_run)


def cache_key(source: Path) -> str:
    listed = (source / "conanfile.txt").read_bytes()
    return f"{platform.system()}-build-{hashlib.sha256(listed).hexdigest()[:8]}"


def build(day: str, source: Path, index: Path, caches: Path, use_cache: bool = True) -> None:
    home, key = Path(tempfile.mkdtemp(dir=caches.parent)) / "home", cache_key(source)
    hit = use_cache and (caches / key).exists()
    if hit:
        shutil.copytree(caches / key, home, symlinks=True)              # restore
    else:
        conan(home, "remote", "remove", "conancenter")
        conan(home, "remote", "add", "upstream", index, "--type=local-recipes-index")
        conan(home, "profile", "detect")
    graph = json.loads(conan(home, "install", source, "--build=missing", "--format=json"))
    node = next(n for n in graph["graph"]["nodes"].values() if n["name"] == "squeeze")
    package = conan(home, "cache", "path", f"{node['ref']}:{node['package_id']}").strip()
    exe = home / ("larkspur.exe" if os.name == "nt" else "larkspur")
    subprocess.run(["cc", "-O2", f"-I{package}/include", "-o", exe, source / "main.c"], check=True,
                   env=dict(os.environ, SOURCE_DATE_EPOCH="1700000000"))         # Windows programs hold a time
    if not hit and use_cache:
        shutil.copytree(home, caches / key, symlinks=True)              # save
    revision = node["ref"].split("#")[1][:7]
    digest = hashlib.sha256(exe.read_bytes()).hexdigest()[:12]
    print(f"{day:<8} {key}  {'hit ' if hit else 'miss' if use_cache else 'off '}  "
          f"squeeze/1.0#{revision}  larkspur {digest}")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as t:
        root = Path(t)
        source, index, caches = root / "source", root / "index", root / "caches"
        source.mkdir(); caches.mkdir()
        (source / "conanfile.txt").write_text("[requires]\nsqueeze/1.0\n")
        (source / "main.c").write_text(PROGRAM)
        publish(index, 258)
        build("Monday", source, index, caches)
        publish(index, 256)
        print("         ... a new recipe revision of squeeze/1.0 appears upstream")
        build("Friday", source, index, caches)
        build("Friday", source, index, caches, use_cache=False)
