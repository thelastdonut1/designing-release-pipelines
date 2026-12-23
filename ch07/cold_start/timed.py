"""Run a script that uses the gate, and say when each look at the machine was finished and what had changed since the one before.

    python timed.py gate_larkspur.py 2.4.1 larkspur-2.4.0-setup.exe
"""
import runpy, sys, time

import gate

began, look, last = time.time(), gate.contents, None


def contents(machine=gate.DRIVE):
    global last
    now = look(machine)
    changed = [] if last is None else sorted(name for name in now.keys() | last.keys() if now.get(name) != last.get(name))
    more = f", {len(changed)} changed: {', '.join(changed[:8])}" if changed else ""
    print(f"   {time.time() - began:5.1f} s  {len(now)} files and entries{more}")
    last = now
    return now


gate.contents = contents
sys.argv = sys.argv[1:]
runpy.run_path(sys.argv[0], run_name="__main__")
