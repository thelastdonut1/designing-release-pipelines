# Chapter 6. Channels and promotion

Programs that need more than Python 3.11 or later say so.

- `fleet.py`: 10,000 installed copies, a release with a fault, and the pointer that moves back.
- `channels.py`: a channel store: releases that never change and a few small files that point at them.
- `channels_race.py`: six writers move one channel at the same time.
- `rustup_channel.py`: moves a real channel pointer under a real client, on this machine only. Needs rustup.
- `only_the_name.py`: proves that a rebuild changed only the name: `python only_the_name.py typescript 5.9.1-rc 5.9.2`. Needs the network.
- `who_gets_it.py`: a candidate goes into a package index: who is given it without asking? Needs npm.
- `wrong_channel.py`: a candidate that knows it is a beta, promoted byte for byte.
- `rollout.py`: who gets the release first? Three ways to pick five percent.
- `detect.py`: how many copies must run a release before a rare failure shows up?.
- `placebo.py`: is it the new code that crashes, or the updating?.
- `downgrade.py`: goes back one version and loses data without an error message.
- `npm_latest_trap.py`: which pointer does `npm publish` move when you fix an old line? It publishes to a registry of its own, on this machine. Needs npm.
- `support_lines.py`: how many release lines are alive at once? Needs schedule.json from https://github.com/nodejs/Release.

The commands with arguments, in an order that works, are in `run.json`.
