# Chapter 10. The evidence bundle

The programs in the order of the chapter's sections. If one needs more than Python 3.11 or later, its line says so.

**The pipeline forgets first**

- `keep_evidence.py`: the folder at the top of the chapter, tried on three stand-in files.

**What is in it**

- `product/`: the made-up product: a small program with real libraries, and one library copied in with its licence.
- `make_release.py`: builds the product twice, collects the evidence and seals the folder. Run it first. Needs `cyclonedx-bom`, `pytest`, `pip-audit`, `cryptography`, Git and the network; use a virtual environment, see its first lines.
- `parts.py`: the parts list: what the generator saw, plus what it could not see.
- `who_lists_what.py`: one product, several parts lists.
- `fields.py`: which of the 17 minimum fields does a parts list fill in? Give it lists.
- `lost_licences.py`: the merge step as it was at first, next to the one in use.
- `hashes_in_zip.py`: do the hashes on the list belong to files that a customer has?.
- `ask_the_program.py`: asks the installed parts what they really run on. Run it with the Python in out/env.
- `node/`: a small Node project and `two_formats.mjs`: one dependency in both formats. `npm install && node two_formats.mjs`.

**The list that has to ship**

- `notices.py`: does the licence text in the zip cover what the parts list names?.

**One list, one signature**

- `bundle.py`: seals a release folder with one signed list, and checks a folder somebody hands you.
- `break_it.py`: damages a sealed folder in different ways and sees which question catches it.

**When a customer asks**

- `answer.py`: answers a customer's questions about one file, starting from the file.

**Checking it in ten years**

- `old_certificate.py`: checks a record whose signing certificate expired long ago. Needs openssl, gh and a list of trusted roots, see its first lines.

The commands with arguments, in an order that works, are in `run.json`.
