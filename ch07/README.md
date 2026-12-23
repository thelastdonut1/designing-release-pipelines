# Chapter 7. Installers and packages

The programs in the order of the chapter's sections. If one needs more than Python 3.11 or later, its line says so.

**Half an upgrade**

- `half_an_upgrade.py`: stops the first one after each change and starts the program.

**Check before you touch anything**

- `preflight.py`: every reason not to install, collected before anything is changed.

**An undo log**

- `installers.py`: three small installers that can be killed at any step: in place, with an undo log, side by side.
- `kill_every_step.py`: kills each installer at every step and looks at what it leaves behind.
- `kill_recovery.py`: kills the recovery as well, and then kills at random moments.
- `forgotten_step.py`: the fault that a kill at every step didn't find.

**Three ways to survive an interruption**

- `three_ways.py`: the three installers next to each other.

**The package is a database**

- `msi_tables.py`: reads the tables of a Windows Installer package, on any system. Give it an .msi.

**The hole in the transaction**

- `custom_action.py`: an installer step that the undo log knows nothing about.

**An upgrade is an uninstall**

- `same_version.py`: which installed version does an upgrade replace? Three ways of numbering a candidate.

**Linux packages: undo up to a line, then resume**

- `deb_walk.py`: watches dpkg install, upgrade, fail, resume, remove and purge a tiny package. Needs dpkg; not as root.

**The library that isn't there**

- `imports.py`: lists the libraries that a Windows program asks for when it starts. Give it a program or a wheel.

**A catalog entry for your installer**

- `cut_script.py`: `curl | sh`, with the connection cut at every byte. Needs a POSIX shell.

**Testing an installer**

- `gate.py`: tries finished packages on a machine that has never seen them. Needs dpkg; not as root.
- `upgrade_matrix.py`: upgrades from every old version, with two kinds of delete list.
