# Chapter 8. Updates

Programs that need more than Python 3.11 or later say so.

- `larkspur.py`: the simplest program that updates itself. try_simplest.py runs it.
- `try_simplest.py`: publishes 2.5.0 on a local server and starts an installed copy twice.
- `disk.py`: three file operations that a test can cut short.
- `slots.py`: a small updater: whole folders that never change, and one file that remembers.
- `kill_everywhere.py`: kills three updaters at every step they take.
- `hold.py`: a release waits a week for the site's yes. Writes 600 MB to the temporary folder.
- `bad_release.py`: ships a version that crashes, and then one that works.
- `migrate.py`: the program goes back to the old version, and its settings don't.
- `polite.py`: limits on time and size, and longer waits after trouble.
- `manners.py`: six servers, five of them in trouble. `python manners.py simplest` tries larkspur.py on two of them.
- `crowd.py`: 100,000 copies ask once an hour. When do the requests arrive?.
- `old_clients.py`: lets every old version update itself to the candidate before the manifest goes live.
- `attacks.py`: three attacks by someone who holds no key. Needs `cryptography`.
- `floor.py`: how far back may a copy go? Three rules.
- `checklist.py`: one complete check, and a list of servers that lie to it. Needs `cryptography`.
- `tuf_attacks.py`: the same kind of attacks on the reference client of The Update Framework. Needs `tuf`.
- `private.py`: an updater that has to show a customer's code. Needs `cryptography`.
- `running_program.py`: replaces a program while it runs. About Linux.
- `deltas.py, blocks.mjs`: how much of a package can a block map reuse? Needs Node and app-builder-lib, see the first lines.
- `pair_delta.py`: the difference between two versions of a file. Needs `zstandard` and two files.

The commands with arguments, in an order that works, are in `run.json`.
