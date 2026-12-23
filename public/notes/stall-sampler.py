"""Name the function that froze your asyncio event loop.

A coroutine ticks every 20 ms. A thread watches it. When the tick is late, the
thread reads what the loop's thread is running and writes it down.

Read the sample count too. 400 ms with 30 samples is ordinary blocking code, or the
loop waiting for a lock, a queue or a future. 800 ms with 1 sample, or none, is something
Python couldn't interrupt: C code that kept the GIL, a garbage collection, or the whole
process being paused. Then look at the other threads it lists.

    python3 stall-sampler.py       # demo with four different culprits

In your own app:

    sampler = StallSampler(package="myapp")
    sampler.start()                # inside the running loop
    ...
    print(sampler.report())

Needs Python 3.11 or newer, standard library only. From https://narun.in/notes/asyncio-event-loop-blocked (MIT licence)
"""
import asyncio
import collections
import concurrent.futures
import json
import os
import re
import selectors
import sys
import threading
import time

if sys.version_info < (3, 11):
    sys.exit("needs Python 3.11 or newer")


# The files asyncio itself runs in, and the functions in them that turn the loop.
MACHINERY = (os.path.dirname(asyncio.__file__) + os.sep, os.path.dirname(concurrent.futures.__file__) + os.sep,
             selectors.__file__, threading.__file__)
LOOP = ("_run_once", "run_forever", "run_until_complete", "run")


def machinery(frame):
    return frame.f_code.co_filename.startswith(MACHINERY)


def idle(frame):
    """Is the loop between two callbacks? Walk outwards: only machinery until we reach the loop itself.

    The innermost frame alone can't tell. future.result() called on the loop also ends in threading.py.
    """
    while frame and machinery(frame):
        if frame.f_code.co_name in LOOP:
            return True
        frame = frame.f_back
    return False


class StallSampler:
    def __init__(self, package="", tick=0.02, late=0.05):
        self.package, self.tick, self.late = package, tick, late
        self.stalls = []           # (seconds, stack, samples)
        self.seen = collections.Counter()
        self.beat = time.perf_counter()

    def start(self):
        self.loop_thread = threading.get_ident()
        self.task = asyncio.get_running_loop().create_task(self._heartbeat())
        self.watcher = threading.Thread(target=self._watch, daemon=True)
        self.watcher.start()

    async def _heartbeat(self):
        while True:
            await asyncio.sleep(self.tick)
            gap = time.perf_counter() - self.beat - self.tick
            if gap > self.late:
                samples = sum(self.seen.values())
                if not samples:        # C code let go of the GIL and we woke up before the watcher
                    self._look()
                self.stalls.append((gap, self.seen.most_common(1)[0][0], samples))
            self.seen.clear()
            self.beat = time.perf_counter()

    def _watch(self):
        while True:
            time.sleep(self.tick / 2)
            if time.perf_counter() - self.beat - self.tick > self.late:
                self._look()

    def _look(self):
        frames = sys._current_frames()
        frames.pop(self.watcher.ident, None)
        frame = frames.pop(self.loop_thread)
        if threading.get_ident() == self.loop_thread:
            name = "nobody could look in time"
        else:
            name = "loop was idle" if idle(frame) else self._name(frame)
            if not machinery(frame):   # the loop is running code. Otherwise it waits: show who for
                self.seen[name] += 1
                return
        others = [self._name(f) for f in frames.values()]
        name += ", other threads: " + (", ".join(others) or "none")
        self.seen[name] += 1

    def _name(self, frame):
        """Innermost function, plus the innermost one from your own code."""
        inner, mine = None, None
        while frame:
            here = f"{frame.f_code.co_qualname} ({os.path.basename(frame.f_code.co_filename)}:{frame.f_lineno})"
            inner = inner or here
            if self.package in frame.f_code.co_filename and not mine:
                mine = here
            frame = frame.f_back
        return inner if mine in (None, inner) else f"{inner}  <-  {mine}"

    def report(self):
        return "\n".join(f"{s * 1000:6.0f} ms  {n:3} samples  {where}" for s, where, n in sorted(self.stalls, reverse=True))


# ---------------------------------------------------------------- the demo

def sync_http_call():
    time.sleep(0.4)                                    # any blocking wait: releases the GIL


def python_loop():
    total = 0
    for i in range(12_000_000):
        total += i * i % 7
    return total


def slow_regex():
    re.match(r"(a+)+$", "a" * 25 + "!")                # one long C call: keeps the GIL


def big_json():
    json.loads(BLOB)


async def main():
    sampler = StallSampler(package="stall-sampler")
    sampler.start()
    for culprit in (sync_http_call, python_loop, slow_regex, big_json):
        await asyncio.sleep(0.1)
        culprit()
        await asyncio.sleep(0.1)
    print("called on the loop")
    print(sampler.report())

    sampler.stalls.clear()
    for culprit in (sync_http_call, python_loop, slow_regex, big_json):
        await asyncio.sleep(0.1)
        await asyncio.to_thread(culprit)
        await asyncio.sleep(0.1)
    print("\nsame functions, moved to a thread")
    print(sampler.report() or "no stalls")


if __name__ == "__main__":
    BLOB = json.dumps([{"id": i, "name": f"row {i}", "tags": ["a", "b"]} for i in range(600_000)])
    asyncio.run(main())
