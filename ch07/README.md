# Chapter 7. Installers and packages

Programs that need more than Python 3.11 or later say so.

- `installers.py`: three small installers that can be killed at any step: in place, with an undo log, side by side.
- `half_an_upgrade.py`: stops the first one after each change and starts the program.
- `kill_every_step.py`: kills each installer at every step and looks at what it leaves behind.
- `kill_recovery.py`: kills the recovery as well, and then kills at random moments.
- `three_ways.py`: the three installers next to each other.
- `forgotten_step.py`: the fault that a kill at every step didn't find.
- `custom_action.py`: an installer step that the undo log knows nothing about.
- `preflight.py`: every reason not to install, collected before anything is changed.
- `same_version.py`: which installed version does an upgrade replace? Three ways of numbering a candidate.
- `upgrade_matrix.py`: upgrades from every old version, with two kinds of delete list.
- `deb_walk.py`: watches dpkg install, upgrade, fail, resume, remove and purge a tiny package. Needs dpkg; not as root.
- `gate.py`: tries finished packages on a machine that has never seen them. Needs dpkg; not as root.
- `cut_script.py`: `curl | sh`, with the connection cut at every byte. Needs a POSIX shell.
- `imports.py`: lists the libraries that a Windows program asks for when it starts. Give it a program or a wheel.
- `msi_tables.py`: reads the tables of a Windows Installer package, on any system. Give it an .msi.
