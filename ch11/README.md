# Chapter 11. After the release

The programs in the order of the chapter's sections. If one needs more than Python 3.11 or later, its line says so.

**At the start of the chapter**

- `who_has.py`: the obvious question: `python who_has.py pillow`.

**Reading the range**

- `osv.py`: reads an OSV record and decides whether one version is affected.
- `naive.py`: the same question with versions compared as text.
- `who_is_affected.py`: asks every release, not every parts list, about one advisory.
- `look_inside.py`: lists the Python packages that are really in a release: a zip, or the folder of an installed copy.
- `cross_check.py`: checks osv.py against other people's answers. Needs the network, `packaging` and npm's `semver`.

**How bad, and how soon**

- `cvss31.py`: a CVSS 3.1 base score from the vector string.

**Present is not the same as affected**

- `open_picture.py`: does the program ever hand a file to the library? Needs Pillow 9.5.0, which needs Python 3.11.

**Fixing what you can't reach**

- `shrink.py`: one line of an old release, run with the Pillow you have. Pillow 10 breaks it.
- `search_bytes.py`: looks for a library in the bytes of a release, not in its file names.
- `two_doors.py`: tries to get a picture into one library by two ways, with the archived packages. Windows, and the Python that each package was made for: 3.9, 3.10 or 3.11.
- `two_doors_linux.py`: the older test on Linux. Pillow 9.5.0 and a TIFF library with WebP support, see its first lines.
- `workaround.py`: what does the advisory's workaround break? Pillow 8.4.0, 9.1.1 or 9.5.0.

**The same question tomorrow**

- `replay.py`: asks one question of every version of the record.
- `watch.py`: yesterday's question again, plus a check that asking works.

**When the flaw is yours**

- `crash/`: an address from a crash report, with the right symbols and the wrong ones. Linux on x86-64, gcc and binutils.

**The first day, written down beforehand**

- `first_hour.py`: two independent looks at every release in the first hour.

**Set-up, and files that other programs use**

- `make_releases.py`: writes the parts lists (`sboms/`) and two indexes (`releases.json`, `releases-evening.json`). Run it first.
- `make_vex.py`: writes our statements about the flaw (`vex/`). Run it second.
- `make_old_release.py`: makes the archived Windows releases in archive/, with the real Pillow inside each. Run it before the programs that open them. Needs pip and the network (13 MB)
- `archive/SHA256SUMS`: the hashes that those releases have on every machine.
- `advisories/`: GitHub's record of CVE-2023-4863 and its earlier versions, under CC BY 4.0, see LICENSE.md there.

**Not in this folder**

- `releases.json`, `releases-evening.json`, `sboms/` and `vex/` are made by `make_releases.py` and `make_vex.py`, and the zip files in `archive/` by `make_old_release.py`.

The commands with arguments, in an order that works, are in `run.json`.
