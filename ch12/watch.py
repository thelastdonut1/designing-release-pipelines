"""Compare what customers can download with what was approved.

`approved` is a small record kept where the pipeline can't write. `public` stands in for the download page: a
real watcher would fetch everything over HTTPS, the way a customer does. Files are compared by hash. A web page
changes for innocent reasons, so for a page the record holds only the addresses it may link to.
"""
import hashlib, json, tempfile
from html.parser import HTMLParser
from pathlib import Path


class Links(HTMLParser):
    def __init__(self, page: str):
        super().__init__()
        self.found = set()
        self.feed(page)

    def handle_starttag(self, tag, attrs):
        self.found |= {value for name, value in attrs if name in ("href", "src") and value}


def record(public: Path) -> dict:
    """What a visitor finds: a hash for each file, a sorted list of links for each web page."""
    return {p.relative_to(public).as_posix():
            sorted(Links(p.read_text(encoding="utf-8")).found) if p.suffix == ".html"
            else hashlib.sha256(p.read_bytes()).hexdigest()
            for p in public.rglob("*") if p.is_file()}


def look(seen: dict, approved: dict) -> list[str]:
    out = []
    for name in sorted(seen | approved):
        if name not in approved:
            verdict = "PUBLIC, BUT NOBODY APPROVED IT"
        elif name not in seen:
            verdict = "approved, but missing"
        elif seen[name] == approved[name]:
            verdict = "ok"
        elif isinstance(seen[name], list):
            verdict = "LINKS TO " + ", ".join(sorted(set(seen[name]) - set(approved[name])) or ["too little"])
        else:
            verdict = "CHANGED SINCE IT WAS APPROVED"
        out.append(f"{name:28} {verdict}")
    return out


if __name__ == "__main__":
    public = Path(tempfile.mkdtemp())
    for version in ("2.4.0", "2.4.1"):
        (public / version).mkdir()
        (public / version / "larkspur-setup.exe").write_bytes(f"installer {version}".encode())
    (public / "install.sh").write_bytes(b"curl the installer, check its hash, run it\n")
    page = '<p>{news}</p><a href="{where}/larkspur-setup.exe">Download Larkspur</a>\n'
    (public / "download.html").write_text(page.format(news="Welcome", where="2.4.1"), encoding="utf-8")
    approved = json.loads(json.dumps(record(public)))          # what the record says after a round trip to disk

    # An innocent edit to the page's text should raise no alarm:
    (public / "download.html").write_text(page.format(news="We moved office", where="2.4.1"), encoding="utf-8")
    assert all(line.endswith(" ok") for line in look(record(public), approved))

    # What someone with an upload key might do, seen from outside:
    (public / "install.sh").write_bytes(b"curl the installer, check its hash, run it, and one line more\n")
    (public / "2.4.2").mkdir()
    (public / "2.4.2" / "larkspur-setup.exe").write_bytes(b"installer 2.4.2")
    (public / "download.html").write_text(page.format(news="We moved office", where="https://files.example"),
                                          encoding="utf-8")
    print("\n".join(look(record(public), approved)))
