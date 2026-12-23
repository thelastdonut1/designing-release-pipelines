"""Run a script that uses the gate, and say when each look at the machine was finished and what had changed since the one before.

    python timed.py 0 gate_larkspur.py 2.4.1 larkspur-2.4.0-setup.exe
    python timed.py 240 gate_larkspur.py 2.4.1 larkspur-2.4.0-setup.exe      as if the installation took four minutes longer
"""
import runpy, sys, time

import gate

began, look, last, run, wait = time.time(), gate.contents, None, gate.run, float(sys.argv[1])


def contents(machine=gate.DRIVE):
    global last
    now = look(machine)
    changed = [] if last is None else sorted(name for name in now.keys() | last.keys() if now.get(name) != last.get(name))
    more = f", {len(changed)} changed: {', '.join(changed[:8])}" if changed else ""
    print(f"   {time.time() - began:5.1f} s  {len(now)} files and entries{more}")
    last = now
    return now


def slowly(command):
    global wait
    result = run(command)
    time.sleep(wait)                                          # after the first command, which is the first installation
    wait = 0
    return result


gate.contents, gate.run = contents, slowly
sys.argv = sys.argv[2:]
runpy.run_path(sys.argv[0], run_name="__main__")
