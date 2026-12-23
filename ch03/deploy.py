"""Hand a library and what it needs to somebody who doesn't use your package manager. Real Conan 2.

`pack` depends on `squeeze`. The customer gets plain folders and build files that don't mention Conan.
"""
import os, tempfile
from pathlib import Path
from cache_history import conan

RECIPE = '''from conan import ConanFile
from conan.tools.files import save

class Library(ConanFile):
    name = "%s"
    version = "1.0"
    settings = "os", "arch", "compiler", "build_type"
    %s
    def package(self):
        save(self, self.package_folder + "/include/%s.h", "#define FROM_%s 1\\n")
'''


def recipe(folder: Path, name: str, needs: str = "") -> Path:
    (folder / name).mkdir()
    (folder / name / "conanfile.py").write_text(RECIPE % (name, needs, name, name.upper()))
    return folder / name


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as t:
        root = Path(t)
        home, out = root / "home", root / "for-customer"
        conan(home, "profile", "detect")
        conan(home, "create", recipe(root, "squeeze"))
        conan(home, "create", recipe(root, "pack", 'requires = "squeeze/1.0"'))
        conan(home, "install", "--requires=pack/1.0", "--deployer=full_deploy", "-g", "CMakeDeps", "--output-folder", out)
        for folder, _, files in sorted(os.walk(out)):
            for f in sorted(files):
                p = (Path(folder) / f).relative_to(out)
                if f not in ("conaninfo.txt", "conanmanifest.txt"):
                    print(p)
        print("still mentions Conan's own folder:", any(str(home) in p.read_text() for p in out.rglob("*.cmake")))
