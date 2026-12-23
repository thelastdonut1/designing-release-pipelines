# Chapter 1. What happens when you push a tag

The programs in the order of the chapter's sections. If one needs more than Python 3.11 or later, its line says so.

**At the start of the chapter**

- `shelf.py`: twenty lines that build a program, put it on a shelf and fetch it. Other programs here use it.

**Nobody knows which one it is**

- `tag_moves.py`: somebody moves a tag, and the name means another commit. Needs Git.

**You can't make it again**

- `two_builds.py`: clones one commit twice, builds both and compares the bytes. Needs Git.

**Half a release**

- `half_release.py`: stops an upload at every possible point: what does a customer see?.

**The wrong people get in**

- `tiny_bucket.py`: a private bucket in one file, on port 9000.
- `who_gets_in.py`: what a signed link lets you do, and what it doesn't.

**The reply that never came**

- `lost_reply.py`: the upload worked and the answer got lost. What does the second try do?.

**The right name on the wrong file**

- `swapped.py`: a checksum next to the file, and somebody who swaps both.
- `verify_record.py`: checks the signed origin record of a real npm package. Needs `sigstore` and the network.
- `forged_record.py`: forges such a record and puts it through the same checks. Needs the same.
