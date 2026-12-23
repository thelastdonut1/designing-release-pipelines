# Chapter 10. The evidence bundle

The programs in the order of the chapter's sections. If one needs more than Python 3.11 or later, its line says so.

**The pipeline forgets first**

- `keep_evidence.py`: the folder at the top of the chapter, tried on three stand-in files.

**What is in it**

- `product/`: the made-up product: a small program with real libraries, and one library copied in with its license.
- `make_release.py`: builds the product twice, collects the evidence and seals the folder. Run it first. Needs `cyclonedx-bom`, `pytest`, `pip-audit`, `cryptography`, Git and the network; use a virtual environment, see its first lines.
- `parts.py`: the parts list: what the generator saw, plus what it could not see.
- `who_lists_what.py`: one product, several parts lists.
- `fields.py`: which of the 17 minimum fields does a parts list fill in? Give it lists.
- `lost_licences.py`: the merge step as it was at first, next to the one in use.
- `hashes_in_zip.py`: do the hashes on the list belong to files that a customer has?
- `ask_the_program.py`: asks the installed parts what they really run on. Run it with the Python in out/env.
- `node/`: a small Node project and `two_formats.mjs`: one dependency in both formats. `npm install && node two_formats.mjs`.

**The list that has to ship**

- `notices.py`: does the license text in the zip cover what the parts list names?

**What was checked**

- `scan.py`: looks up a parts list in a database of known flaws, and counts the parts that nobody could look up. Needs `pip-audit` and the network.
- `decided.py`: does every finding of the scan have a decision? The release waits until it does.

**One list, one signature**

- `bundle.py`: seals a release folder with one signed list, and checks a folder somebody hands you: `python bundle.py FOLDER PUBLIC-KEY-FILE`.
- `break_it.py`: damages a sealed folder in different ways and sees which question catches it.
- `stamp.py`: a time server for this lab, and the check of its stamps. Needs the `openssl` program.

**When a customer asks**

- `answer.py`: answers a customer's questions about one file, starting from the file.

**Checking it in ten years**

- `old_certificate.py`: checks a record whose signing certificate expired long ago. Needs openssl, gh and a list of trusted roots, see its first lines.

The commands with arguments, in an order that works, are in `run.json`.
