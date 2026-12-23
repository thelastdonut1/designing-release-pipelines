# Chapter 13. Operating the pipeline

The programs in the order of the chapter's sections. If one needs more than Python 3.11 or later, its line says so.

**A rehearsal stops where the risk starts**

- `bad_day.py`: a registry that misbehaves, with one port for each fault. Takes about a minute.

**Dying in the middle**

- `release.py`: publishes in five steps and keeps a record, so that a later run can carry on.
- `kill_test.py`: kills release.py at every dangerous moment and runs it again. `--twice` kills the second run too.

**Failures that make no noise**

- `overdue.py, dates.json`: will everything still be alive on release day? `python overdue.py dates.json 2026-12-22 2027-01-20`.

**The fire drill**

- `drill.py`: can we still build the versions we already shipped? Needs Git, pip 25.3 or later and the network.
- `guess.py`: the same, with the build tool put back by guessing. Needs Python 3.11 as well.

The commands with arguments, in an order that works, are in `run.json`.
