"""Which slow calls freeze your asyncio loop even from a thread, and where can you put them instead?

First: common standard library calls in asyncio.to_thread style, and how long the loop was stuck.
Then: a runaway regex and a big json.loads in a thread, a process and a subinterpreter. The JSON
runs twice, once sending the whole parsed result back and once sending back only its length. The
last row sends parsed rows over there and gets one number back.
Last: how long 160 bytes take to a local echo server and back while a plain Python loop runs.

    python3 gil-escape.py

Subinterpreters need Python 3.14. Standard library only, takes a minute or two.
From https://narun.in/notes/asyncio-event-loop-blocked (MIT licence)
"""
import asyncio
import bz2
import csv
import hashlib
import io
import json
import os
import pickle
import re
import statistics
import subprocess
import sys
import tempfile
import time
import zlib
from concurrent import futures


def regex(_):
    re.match(r"(a+)+$", "a" * 25 + "!")


def parse_and_return_all(path):
    with open(path) as f:
        return json.loads(f.read())


def parse_and_return_length(path):
    with open(path) as f:
        return len(json.loads(f.read()))


def python_loop(seconds):
    end, n = time.perf_counter() + seconds, 0
    while time.perf_counter() < end:
        n += 1


ECHO = """
import socket
server = socket.create_server(("127.0.0.1", 0))
print(server.getsockname()[1], flush=True)
client, _ = server.accept()
client.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
while data := client.recv(4096):
    client.sendall(data)
"""


async def round_trips(pools):
    server = subprocess.Popen([sys.executable, "-c", ECHO], stdout=subprocess.PIPE, text=True)
    reader, writer = await asyncio.open_connection("127.0.0.1", int(server.stdout.readline()))

    async def trips(job=None):
        times = []
        while not job.done() if job else len(times) < 500:
            start = time.perf_counter()
            writer.write(b"x" * 160)               # 20 ms of phone audio
            await reader.readexactly(160)
            times.append((time.perf_counter() - start) * 1000)
        return f"{statistics.median(times):16.2f}{max(times):16.1f}"

    print(f"\n{'160 bytes there and back':28}{'median ms':>16}{'slowest ms':>16}")
    print(f"{'nothing else running':28}{await trips()}")
    for name, pool_class in pools.items():
        with pool_class(max_workers=1) as pool:
            await longest_freeze(pool, len, "warm-up")
            job = asyncio.get_running_loop().run_in_executor(pool, python_loop, 3)
            await asyncio.sleep(0.1)
            print(f"{'Python loop in a ' + name:28}{await trips(job)}")
            await job
    writer.close()
    await writer.wait_closed()     # server.wait() first would block the loop, and the close needs the loop
    server.wait()


async def longest_freeze(pool, job, path):
    worst, last, done = 0, time.perf_counter(), False

    async def heartbeat():
        nonlocal worst, last
        while not done:
            await asyncio.sleep(0.005)
            now = time.perf_counter()
            worst, last = max(worst, now - last - 0.005), now

    beat = asyncio.create_task(heartbeat())
    await asyncio.sleep(0.05)
    await asyncio.get_running_loop().run_in_executor(pool, job, path)
    await asyncio.sleep(0.05)
    done = True
    await beat
    return worst * 1000


async def which_calls(rows):
    blob, pickled = json.dumps(rows), pickle.dumps(rows)
    text, noise = blob.encode() * 2, os.urandom(1 << 20) * 150
    table = "\n".join(["a,b,c,1,2,3"] * 1_500_000)
    calls = {
        "json.loads": lambda _: json.loads(blob),
        "json.dumps": lambda _: json.dumps(rows),
        "pickle.loads": lambda _: pickle.loads(pickled),
        "re, runaway": regex,
        "csv.reader": lambda _: list(csv.reader(io.StringIO(table))),
        "sorted, long string": lambda _: sorted(blob),
        "hashlib.sha256": lambda _: hashlib.sha256(noise).digest(),
        "zlib.compress": lambda _: zlib.compress(text),
        "bz2.compress": lambda _: bz2.compress(text[:20_000_000]),
    }
    print(f"{'from a thread':28}{'the call takes':>16}{'loop frozen':>16}")
    with futures.ThreadPoolExecutor(1) as pool:
        await longest_freeze(pool, len, "warm-up")
        for name, call in calls.items():
            start = time.perf_counter()
            call(None)
            took = (time.perf_counter() - start) * 1000
            froze = statistics.median([await longest_freeze(pool, call, None) for _ in range(5)])
            print(f"{name:28}{took:16.0f}{froze:16.0f}")


async def main():
    rows = [{"id": i, "name": f"row {i}", "tags": ["a", "b"]} for i in range(600_000)]
    print(f"Python {sys.version.split()[0]}, all times in ms, freezes are the median of 5\n")
    await which_calls(rows)
    with tempfile.NamedTemporaryFile("w", suffix=".json") as f:
        json.dump(rows, f)
        f.flush()
        pools = {"thread": futures.ThreadPoolExecutor, "process": futures.ProcessPoolExecutor}
        if sys.version_info >= (3, 14):
            pools["subinterpreter"] = futures.InterpreterPoolExecutor
        print(f"\n{'loop frozen, work runs in':28}" + "".join(f"{name:>16}" for name in pools))
        jobs = {"runaway regex": (regex, None), "parse, return all": (parse_and_return_all, f.name),
                "parse, return length": (parse_and_return_length, f.name), "send rows, return length": (len, rows)}
        for label, (job, argument) in jobs.items():
            row = []
            for pool_class in pools.values():
                with pool_class(max_workers=1) as pool:
                    await longest_freeze(pool, len, "warm-up")       # starting a worker costs time too
                    row.append(statistics.median([await longest_freeze(pool, job, argument) for _ in range(5)]))
            print(f"{label:28}" + "".join(f"{ms:16.0f}" for ms in row))
        await round_trips(pools)


if __name__ == "__main__":
    asyncio.run(main())
