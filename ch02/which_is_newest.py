"""Give the same version strings to real tools and see what order they come back in.

    npm install semver            (in this folder)
    pip install packaging
    python which_is_newest.py

Tools that are not installed are reported and skipped. Nothing here compares versions by itself,
except the first row, which is what you get from an ordinary text sort.
"""
import functools, os, shutil, subprocess, tempfile

RELEASES = ["2.9.0", "2.10.0-rc.1", "2.10.0-rc.2", "2.10.0-rc.10", "2.10.0"]        # as they were made
PAIRS = [("2.9.0", "2.10.0"), ("2.10.0-rc.1", "2.10.0"), ("2.10.0-rc2", "2.10.0-rc10"),
         ("2.4.1-1", "2.4.1"), ("2.4.1+build.7", "2.4.1"), ("2.4.1-17-g9f1c2ab", "2.4.1")]
ENV = os.environ | {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1", "LC_ALL": "C",
                    "GIT_AUTHOR_NAME": "demo", "GIT_AUTHOR_EMAIL": "demo@example.com",
                    "GIT_COMMITTER_NAME": "demo", "GIT_COMMITTER_EMAIL": "demo@example.com"}


def run(*command: str, stdin: str = "", cwd: str | None = None) -> str:
    program = shutil.which(command[0])
    if not program:
        raise LookupError(command[0] + " is not installed")
    done = subprocess.run([program, *command[1:]], input=stdin, cwd=cwd, env=ENV, capture_output=True, text=True)
    if done.returncode:
        raise ValueError((done.stderr or done.stdout).strip().splitlines()[-1])
    return done.stdout


def npm(a: str, b: str) -> int:
    code = "const s=require('semver'),[a,b]=process.argv.slice(1);" \
           "if(!s.valid(a)||!s.valid(b))throw 'invalid';console.log(s.compare(a,b))"
    return int(run("node", "-e", code, a, b))


def pip(a: str, b: str) -> int:
    from packaging.version import Version
    return (Version(a) > Version(b)) - (Version(a) < Version(b))


def ruby(a: str, b: str) -> int:
    return int(run("ruby", "-e", "puts Gem::Version.new(ARGV[0]) <=> Gem::Version.new(ARGV[1])", a, b))


def dpkg(a: str, b: str) -> int:
    def says(op: str) -> bool:
        return subprocess.run(["dpkg", "--compare-versions", a, op, b]).returncode == 0
    if not shutil.which("dpkg"):
        raise LookupError("dpkg is not installed")
    return says("gt") - says("lt")


def by_pairs(compare):
    return lambda versions: sorted(versions, key=functools.cmp_to_key(compare))


def gnu_sort(versions: list[str]) -> list[str]:
    try:
        return run("sort", "-V", stdin="\n".join(versions) + "\n").split()
    except ValueError:                                     # Windows has a sort of its own
        raise LookupError("this system's sort doesn't know -V")


def git_tags(*options: str):
    def order(versions: list[str]) -> list[str]:
        with tempfile.TemporaryDirectory() as folder:
            run("git", "init", "-q", cwd=folder)
            run("git", "commit", "-q", "--allow-empty", "-m", "x", cwd=folder)
            for version in versions:
                run("git", "tag", "v" + version, cwd=folder)
            return [tag[1:] for tag in run("git", *options, cwd=folder).split()]
    return order


SORTERS = {
    "plain text": sorted,
    "git tag": git_tags("tag"),
    "npm semver": by_pairs(npm),
    "pip (packaging)": by_pairs(pip),
    "RubyGems": by_pairs(ruby),
    "dpkg": by_pairs(dpkg),
    "sort -V": gnu_sort,
    "git, version sort": git_tags("tag", "--sort=version:refname"),
}

if __name__ == "__main__":
    print("oldest to newest, according to")
    for name, order in SORTERS.items():
        try:
            print(f"  {name:18}", "  ".join(order(RELEASES)))
        except (LookupError, ImportError) as problem:
            print(f"  {name:18} skipped: {problem}")

    print(f"\n{'':39}{'npm':12}{'pip':17}dpkg")
    for a, b in PAIRS:
        answers = []
        for compare in (npm, pip, dpkg):
            try:
                answers.append({-1: "older", 0: "the same", 1: "newer"}[compare(a, b)])
            except (LookupError, ImportError):
                answers.append("skipped")
            except ValueError:
                answers.append("not a version")
        print(f"{a:17} next to {b:13}{answers[0]:12}{answers[1]:17}{answers[2]}")
