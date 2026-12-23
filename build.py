"""Stands in for a real build: two small files with made-up contents."""
from pathlib import Path
import tabulate

version = Path("version.txt").read_text().strip()
dist = Path("dist")
dist.mkdir(exist_ok=True)
(dist / f"larkspur-{version}-setup.exe").write_text(f"not an installer, a test. tabulate {tabulate.__version__}\n")
(dist / f"larkspur-{version}-win-x64.zip").write_text("not a zip, a test\n")
print(*sorted(p.name for p in dist.iterdir()), sep="\n")
