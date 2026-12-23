"""Can a customer read a file while it is being copied? Usage: python half_copied.py"""
import os, shutil, tempfile, threading
from pathlib import Path

SIZE = 300_000_000

with tempfile.TemporaryDirectory() as temp:
    new, shelf = Path(temp) / "new.exe", Path(temp) / "setup.exe"
    new.write_bytes(os.urandom(1 << 20) * (SIZE >> 20))
    for title, copy in (
            ("copy to its name", lambda: shutil.copyfileobj(new.open("rb"), shelf.open("wb"))),
            ("copy, then rename", lambda: (shutil.copy(new, f"{shelf}.part"),
                                           os.replace(f"{shelf}.part", shelf)))):
        shelf.write_bytes(b"old")
        worker = threading.Thread(target=copy)
        worker.start()
        sizes = set()
        while worker.is_alive():
            sizes.add(shelf.stat().st_size)
        worker.join()
        whole = {3, new.stat().st_size}
        print(f"{title:18} sizes seen during the copy: {len(sizes)}, of which incomplete: {len(sizes - whole)}")
