# Chapter 8. Updates

The programs in the order of the chapter's sections. If one needs more than Python 3.11 or later, its line says so.

**At the start of the chapter**

- `larkspur.py`: the simplest program that updates itself. try_simplest.py runs it.
- `try_simplest.py`: publishes 2.5.0 on a local server and starts an installed copy twice.

**Overwriting yourself**

- `running_program.py`: replaces a program while it runs. About Linux.

**Two slots and a pointer**

- `slots.py`: a small updater: whole folders that never change, and one file that remembers.
- `disk.py`: file operations that a test can cut short, and a lock.
- `kill_everywhere.py`: kills three updaters at every step they take.
- `scanner.py`: a virus scanner has just opened the new version when the updater wants to rename it.

**The customer says when**

- `hold.py`: a release waits a week for the site's yes. Writes 600 MB to the temporary folder.

**It installed, and it won't start**

- `bad_release.py`: ships a version that crashes, and then one that works.
- `impatient.py`: a version that starts slowly, and somebody who clicks three times.
- `two_at_once.py`: two programs that change one file: the updater and the program itself.
- `migrate.py`: the program goes back to the old version, and its settings don't.

**A hundred thousand copies ask**

- `polite.py`: limits on time and size, and longer waits after trouble.
- `manners.py`: six servers, five of them in trouble. `python manners.py simplest` tries larkspur.py on two of them.
- `crowd.py`: 100,000 copies ask once an hour. When do the requests arrive?
- `company.py`: the update check inside a company: a proxy that wants a password, and HTTPS that is opened and signed again. Needs `cryptography`.

**Old copies read new manifests**

- `old_clients.py`: lets every old version update itself to the candidate before the manifest goes live.

**Sending less**

- `deltas.py`, `blocks.mjs`: how much of a package can a block map reuse? Needs Node and app-builder-lib, see the first lines.
- `pair_delta.py`: the difference between two versions of a file. Needs `zstandard` and two files.

**What a valid signature doesn't say**

- `attacks.py`: three attacks by someone who holds no key. Needs `cryptography`.
- `floor.py`: how far back may a copy go? Three rules.
- `checklist.py`: one complete check, and a list of servers that lie to it. Needs `cryptography`.
- `more_attacks.py`: attacks that the list doesn't try, on the updater as it was and as it is. Needs `cryptography`.
- `tuf_attacks.py`: the same kind of attacks on the reference client of The Update Framework. Needs `tuf`.
- `weekly.py`: the weekly signature, with a key of its own that can do nothing else. Needs `cryptography`.
- `notice.py`: the small version: a check that tells the user about a release and replaces nothing. Needs `cryptography`.

**Which library**

- `tufup_slots.py`: tufup checks and downloads, two people sign, and our slots replace and remember. Needs `tufup` 0.10.0.

**When the downloads aren't public**

- `private.py`: an updater that has to show a customer's code. Needs `cryptography`.

The commands with arguments, in an order that works, are in `run.json`.
