#!/usr/bin/env python3
"""One heavy job at a time on this machine. For people, scripts and coding agents.

    heavy.py ./render.sh --quality high        wait for a turn, then run it
    heavy.py --wait 600 -- python train.py     give up after 10 minutes in the queue
    heavy.py --batch jobs.txt                  many jobs, as few turns as possible

jobs.txt has one job per line: "<estimated minutes> <shell command>".

A second lock is a second lane. For small jobs that shouldn't stand behind big ones:

    HEAVY_LOCK=~/.quick.lock heavy.py --turn 0.75 --max-gb 7 --min-free 30 -- ./cut.sh

Exit code: the command's own, or 75 = nothing ran, try later, 124 = over the time
limit, 125 = over the memory or disk limit, 127 = no such command. An agent can act
on a number.

A job may use half of the machine's memory, and starts when half is free. Change that with
--max-gb and --min-free. When the job ends, everything it started is stopped too, including
browsers and daemons that detached themselves. (Unless they did it and lost their parent
within 2 seconds: then nobody saw where they came from.)

The lock file stays there, empty, for ever. That's normal. Don't delete it: whoever
comes next would lock a new file and run beside the job that holds the old one.

macOS and Linux, Python 3.9+, standard library only.
From https://narun.in/notes/coding-agents-one-laptop (MIT licence)
"""
import argparse
import ctypes
import fcntl
import os
import re
import shutil
import signal
import subprocess
import sys
import time

LOCK = os.path.expanduser(os.environ.get("HEAVY_LOCK", "~/.heavy.lock"))
MAC = sys.platform == "darwin"
STOP = (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)


def say(text):
    print(f"[heavy {time.strftime('%T')}] {text}", file=sys.stderr, flush=True)


def free_percent():
    """Memory you could use right now. Swap in use says nothing: it stays used long after a job ends."""
    if MAC:
        out = subprocess.run(["memory_pressure", "-Q"], capture_output=True, text=True).stdout
        return int(re.search(r"free percentage: (\d+)%", out).group(1))
    with open("/proc/meminfo") as f:
        kb = {line.split(":")[0]: int(line.split()[1]) for line in f}
    return 100 * kb["MemAvailable"] // kb["MemTotal"]


def total_gb():
    return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2 ** 30


def family(root, known):
    """Everyone the job started: its process group, plus children that left it (browsers do that).

    `known` remembers them with their start time. A child whose parent died is still ours, and a new
    process that happens to get an old number isn't.
    """
    out = subprocess.run(["ps", "-axo", "pid=,ppid=,pgid=,lstart="], capture_output=True, text=True).stdout
    rows = [line.split(None, 3) for line in out.splitlines()]
    rows = [(int(pid), int(parent), int(group), start) for pid, parent, group, start in rows]
    started = {pid: start for pid, _, _, start in rows}
    for pid in [p for p, start in known.items() if started.get(p) != start]:
        del known[pid]
    grew = True
    while grew:
        new = {pid: start for pid, parent, group, start in rows
               if pid not in known and (group == root or parent == root or parent in known)}
        known.update(new)
        grew = bool(new)
    return list(known)


def used_gb(pids):
    """Memory of these processes.

    macOS: physical footprint, which counts GPU and swapped or compressed pages. Resident size misses both.
    It leaves out files that are only mapped into memory, like some model weights.
    Linux: resident + swapped. For a limit the kernel enforces, use systemd-run -p MemoryMax=20G -p MemorySwapMax=0.
    """
    total = 0
    for pid in pids:
        if MAC:
            info = (ctypes.c_uint64 * 64)()     # struct rusage_info_v0: uuid (2 words), then ri_phys_footprint at 9
            if ctypes.CDLL(None).proc_pid_rusage(pid, 0, info) == 0:
                total += info[9]
        else:
            try:
                with open(f"/proc/{pid}/status") as f:
                    total += sum(int(x.split()[1]) * 1024 for x in f if x.startswith(("VmRSS", "VmSwap")))
            except OSError:
                pass
    return total / 2 ** 30


def run(command, limits, deadline, lock):
    """Run one job in its own process group and stop everything it started if it breaks a limit."""
    child = subprocess.Popen(command, shell=isinstance(command, str), start_new_session=True,
                             pass_fds=[lock.fileno()],     # if we get killed, the job still holds the lock
                             env={**os.environ, "HEAVY_HELD": str(os.getpid())})
    code, checked, known = None, 0.0, {}
    try:
        while child.poll() is None:
            now, why = time.monotonic(), None
            if now > deadline:
                why, code = "time limit reached", 124
            elif now - checked >= 2:
                checked = now
                used, disk = used_gb(family(child.pid, known)), shutil.disk_usage(limits.disk_path).free / 1e9
                if used > limits.max_gb:
                    why, code = f"using {used:.1f} GB, limit {limits.max_gb:.1f}", 125
                elif disk < limits.min_disk:
                    why, code = f"{disk:.0f} GB of disk left, floor {limits.min_disk}", 125
            if why:
                say(f"stopping the job: {why}")
                break
            time.sleep(0.1)
        return code if code is not None else child.returncode if child.returncode >= 0 else 128 - child.returncode
    finally:                                    # also runs on Ctrl-C and SIGTERM
        old = {s: signal.signal(s, signal.SIG_IGN) for s in STOP}   # a second Ctrl-C must not skip the clean-up
        for sig in (signal.SIGTERM, signal.SIGKILL):
            left = family(child.pid, known)
            for stop, target in [(os.killpg, child.pid)] + [(os.kill, pid) for pid in left]:
                try:
                    stop(target, sig)
                except (ProcessLookupError, PermissionError):   # already gone (macOS says the second)
                    pass
            for _ in range(50):                 # 5 s for all of them to go, not just the first process
                child.poll()
                left = left and family(child.pid, known)
                if not left:
                    break
                time.sleep(0.1)
            if not left:
                break
        for s, handler in old.items():
            signal.signal(s, handler)


class Turn:
    """The lock. The kernel drops it when we and the job are both gone, so there is no stale lock to clean up."""

    def __init__(self, limits):
        self.limits = limits

    def __enter__(self):
        start = time.monotonic()
        self.file = open(LOCK, "a")
        if self.limits.wait is not None:
            signal.signal(signal.SIGALRM, self.too_late)
            signal.setitimer(signal.ITIMER_REAL, max(self.limits.wait, 0.01))
        fcntl.flock(self.file, fcntl.LOCK_EX)   # sleeps in the kernel's queue. No polling, no back-off
        if free_percent() < self.limits.min_free:
            say(f"next in line, waiting for {self.limits.min_free:.0f}% of memory to be free")
        while free_percent() < self.limits.min_free:
            time.sleep(1)                       # first in line, so wait here for the memory
        signal.setitimer(signal.ITIMER_REAL, 0)
        self.began = time.monotonic()
        say(f"my turn after {self.began - start:.0f} s")
        return self

    @staticmethod
    def too_late(*_):
        say("not started, try again later")
        sys.exit(75)

    def left(self):
        return self.limits.turn * 60 - (time.monotonic() - self.began)

    def __exit__(self, *_):
        fcntl.flock(self.file, fcntl.LOCK_UN)   # by hand, in case a stray background process still has the file
        self.file.close()
        say(f"done after {time.monotonic() - self.began:.0f} s")


def batch(path, limits):
    with open(path) as f:
        jobs = [line.strip().split(" ", 1) for line in f if line.strip() and not line.startswith("#")]
    jobs = [(float(minutes), command) for minutes, command in jobs]
    if any(minutes > limits.turn for minutes, _ in jobs):
        sys.exit(f"a job is longer than one turn ({limits.turn} min): split it")
    if os.environ.get("HEAVY_HELD"):            # already inside a turn: just run them
        return next((code for _, c in jobs for code in [subprocess.call(c, shell=True)] if code), 0)
    while jobs:
        with Turn(limits) as turn:              # each new turn starts at the back of the queue
            limits.wait, first = None, True     # 75 must mean "nothing ran", so only the first turn can time out
            while jobs and (first or jobs[0][0] * 60 <= turn.left()):
                first = False
                minutes, command = jobs.pop(0)
                say(f"job: {command[:100]}")
                code = run(command, limits, turn.began + limits.turn * 60, turn.file)
                if code:
                    say(f"stopped, {len(jobs)} jobs not run")
                    return code
    return 0


def main():
    p = argparse.ArgumentParser(description="One heavy job at a time.")
    p.add_argument("--batch", metavar="FILE")
    p.add_argument("--wait", type=float, help="seconds to queue before giving up with 75")
    p.add_argument("--turn", type=float, default=15, help="minutes one turn may last")
    p.add_argument("--max-gb", type=float, default=total_gb() / 2, help="default: half of this machine")
    p.add_argument("--min-free", type=float, default=50, help="percent of memory free before starting")
    p.add_argument("--min-disk", type=float, default=25, help="GB of disk that must stay free")
    p.add_argument("--disk-path", default="/")
    p.add_argument("command", nargs=argparse.REMAINDER)
    a = p.parse_args()
    command = a.command[1:] if a.command[:1] == ["--"] else a.command
    for s in STOP:
        signal.signal(s, lambda number, _: sys.exit(128 + number))
    if a.batch:
        sys.exit(batch(a.batch, a))
    if not command:
        p.error("nothing to run")
    if os.environ.get("HEAVY_HELD"):            # a job that calls heavy.py again would wait for itself
        os.execvp(command[0], command)
    if not shutil.which(command[0]):            # say so now, not after an hour in the queue
        say(f"no such command: {command[0]}")
        sys.exit(127)
    with Turn(a) as turn:
        code = run(command, a, turn.began + a.turn * 60, turn.file)
    sys.exit(code)


if __name__ == "__main__":
    main()
