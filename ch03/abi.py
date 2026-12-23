"""One C++ library, one customer, and a setting that the two of them don't agree on.

The setting is the one in GCC's standard library that picks the older or the newer form of std::string.
"""
import re, subprocess, tempfile
from pathlib import Path

LIBRARY = '''#include <string>
namespace squeeze { int runs(const std::string &s) {
    int best = 0, now = 0; char last = 0;
    for (char c : s) { now = c == last ? now + 1 : 1; last = c; if (now > best) best = now; }
    return best; } }
extern "C" int squeeze_runs(const char *s) { return squeeze::runs(s); }
'''
CPP = '#include <string>\nnamespace squeeze { int runs(const std::string &); }\n' \
      'int main() { return squeeze::runs("aabbbb") == 4 ? 0 : 1; }\n'
C = 'extern "C" int squeeze_runs(const char *);\n' \
    'int main() { return squeeze_runs("aabbbb") == 4 ? 0 : 1; }\n'


def customer(folder: Path, program: str) -> str:
    (folder / "main.cpp").write_text(program)
    r = subprocess.run(["g++", "-O2", "main.cpp", "libsqueeze.a", "-o", "main"], cwd=folder, capture_output=True, text=True)
    if r.returncode:
        return re.search(r"undefined reference to .*?std::__cxx11::", r.stderr).group() + "..."
    return "links and runs" if subprocess.run([folder / "main"]).returncode == 0 else "links and fails"


def ship(folder: Path, setting: str) -> None:
    """Compile the library the way its maker does."""
    for cmd in (["g++", "-O2", f"-D_GLIBCXX_USE_CXX11_ABI={setting}", "-c", "squeeze.cpp"],
                ["ar", "rcs", "libsqueeze.a", "squeeze.o"]):
        subprocess.run(cmd, cwd=folder, check=True)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as t:
        d = Path(t)
        (d / "squeeze.cpp").write_text(LIBRARY)
        ship(d, "1")
        print("C++ interface, same setting    ", customer(d, CPP))
        ship(d, "0")
        print("C++ interface, other setting   ", customer(d, CPP))
        print("C interface, other setting     ", customer(d, C))
