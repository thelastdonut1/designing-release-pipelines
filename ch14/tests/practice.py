"""What the tests share: a throwaway copy of this project that is a real Git repository."""
import copy
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT))

from pipeline.bucket import INDEX, Store                                    # noqa: E402
from pipeline.build import locked_wheels                                    # noqa: E402
from pipeline.common import git                                             # noqa: E402

os.environ.update({"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
                   "GIT_AUTHOR_NAME": "test", "GIT_AUTHOR_EMAIL": "t@example.com",
                   "GIT_COMMITTER_NAME": "test", "GIT_COMMITTER_EMAIL": "t@example.com"})


class Practice:
    def __init__(self, folder: Path):
        self.folder, self.work = folder, folder / "work"
        self.store = Store(self.work / "bucket")
        shutil.copytree(ROOT, folder, ignore=shutil.ignore_patterns(
            "work", ".venv", ".git", "__pycache__", "release-key.pub"))
        git(folder, "init", "--quiet")
        self.pipeline("keygen")

    def commit(self, version: str, note: str = "") -> None:
        """Make this the version, commit it, and put its tag there."""
        file = self.folder / "larkspur" / "src" / "larkspur" / "__init__.py"
        line = f'__version__ = "{version}"  # {note}'
        file.write_bytes(re.sub(rb"__version__ = .*", line.encode(), file.read_bytes()))
        git(self.folder, "add", ".")
        git(self.folder, "commit", "--quiet", "--message", f"{version} {note}")
        git(self.folder, "tag", "--force", f"v{version}")
        if not (self.work / "wheels").exists():     # downloaded once, then copied around
            locked_wheels(self.folder, "HEAD", ROOT / "work" / "wheels")
            shutil.copytree(ROOT / "work" / "wheels", self.work / "wheels")

    def start(self, *arguments: str, trouble: str = "") -> subprocess.Popen:
        """Start the pipeline in its own process, with something going wrong if asked."""
        script = [str(ROOT / "tests" / "trouble.py"), trouble] if trouble else []
        command = [sys.executable, *(script or ["-m", "pipeline"]), *arguments]
        return subprocess.Popen(command, cwd=self.folder, text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT)

    def pipeline(self, *arguments: str, trouble: str = "", code: int = 0) -> str:
        process = self.start(*arguments, trouble=trouble)
        output, _ = process.communicate(timeout=120)
        assert process.returncode == code, f"{arguments}: {process.returncode}\n{output}"
        return output

    def index(self) -> dict:
        return json.loads(self.store.newest(INDEX)[1])

    @contextmanager
    def twin(self):
        """A copy of this project as it is now, with its runs and its bucket."""
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            twin = copy.copy(self)
            twin.folder = Path(folder) / "project"
            twin.work = twin.folder / "work"
            twin.store = Store(twin.work / "bucket")
            shutil.copytree(self.folder, twin.folder)
            yield twin


def new_practice(test, *versions: str) -> Practice:
    """A practice project that lasts as long as the test, with these versions committed."""
    temporary = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
    test.addCleanup(temporary.cleanup)
    practice = Practice(Path(temporary.name) / "project")
    for version in versions:
        practice.commit(version)
    return practice
