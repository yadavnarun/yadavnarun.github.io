---
name: What froze my event loop
kind: Tool
short: How to get the name of the function blocking asyncio, why a thread often doesn't fix it, and why another process sometimes doesn't either.
metaTitle: Find What Blocks Your asyncio Event Loop, by Name
metaDesc: Name the function blocking your asyncio loop in four lines. Why to_thread doesn't help with json or regex, and when another process doesn't either.
h1: Name the function that froze your asyncio event loop
published: 2026-12-23
updated: 2026-12-23
order: 6
group: Engineering
services: voice-ai-agents, llm-application-development
related: voice-agent-latency-wrong-span, mcp-tool-timeout, llm-failover-lost-tool-calls, coding-agents-one-laptop, opentelemetry-failed-to-detach-context-llm-streaming, mcp-attempted-to-exit-cancel-scope-different-task, event-loop-is-closed-asyncopenai-asyncanthropic-second-call
---

Re-arm Python's `faulthandler` from a coroutine that ticks every 20 ms. When the loop freezes, the timer runs out and you get the stack of every thread, with the guilty function in it. It takes four lines. Then check what kind of function it is before you wrap it in `asyncio.to_thread`: `json.loads`, `re`, `pickle` and `sorted` froze my loop just as long from a thread. And moving them to another process only helped when little had to travel, in both directions.

## The usual advice, and the hole in it

On a voice server, one 300 ms freeze is a gap in the audio of every call on that process. So you look up "asyncio blocking", and the advice is always the same: find the blocking call, wrap it in `asyncio.to_thread`. Fair. Two things are missing: how do you find it, and what if the thread doesn't help?

I hit this on a voice server that froze for whole seconds under load. The worst one was a library building its data the first time somebody needed it. Moving it to a thread didn't help. The loop still froze, because the work was one long call into C code that never let go of the GIL. Python can only run one thread at a time (unless you're on a free-threaded build), so the loop had to wait anyway.

First make sure this is your problem. "The app hangs" can be two different bugs:

^ Which tool for which problem
| What you see | What it is | Use |
|---|---|---|
| Everything freezes, then carries on | The loop is blocked | The four lines below |
| Everything is frozen right now | The loop is blocked | `py-spy dump`, or `python -m profiling.sampling dump` on 3.15 |
| One request never finishes, the rest are fine | A task waits for something that never comes | `python -m asyncio pstree` on [3.14 or newer](https://docs.python.org/3/library/asyncio-tools.html) |
| Nothing is wrong yet | You'd like to keep it that way | Ruff's `ASYNC` rules |

This note is about the first two.

## Four lines that name it

```python a freeze detector from the standard library
async def beat():
    while True:
        faulthandler.dump_traceback_later(0.15)   # each call resets the timer
        await asyncio.sleep(0.02)
```

As long as the loop runs, the timer never gets there. When something blocks for 150 ms, it fires and [prints every thread's stack](https://docs.python.org/3/library/faulthandler.html). The timer lives in a C thread, so code that's holding the GIL can't stop it.

Start it with `task = asyncio.create_task(beat())` and [keep that reference](https://docs.python.org/3/library/asyncio-task.html#asyncio.create_task), or Python may throw the task away. Call `faulthandler.cancel_dump_traceback_later()` when you shut down, otherwise it fires one last time.

I tried it on a slow regex and a big JSON parse, started from the loop and from a thread, on two Python versions and a busy machine. It named the right function 120 times out of 120.

## When you want numbers too

`faulthandler` gives you a stack in your logs. It doesn't say how long the freeze was, and you can't put it next to a latency chart. So I also have a small sampler: a coroutine that ticks, and a thread that watches the tick and writes down what's running when it's late.

```python the core of stall-sampler.py
async def heartbeat(self):
    while True:
        await asyncio.sleep(self.tick)                      # 20 ms
        gap = time.perf_counter() - self.beat - self.tick
        if gap > self.late:                                 # 50 ms late
            samples = sum(self.seen.values())
            if not samples:                                 # we woke up before the watcher did
                self.look()
            self.stalls.append((gap, self.seen.most_common(1)[0][0], samples))
        self.seen.clear()
        self.beat = time.perf_counter()

def watch(self):                                            # in a thread
    while True:
        time.sleep(self.tick / 2)
        if time.perf_counter() - self.beat - self.tick > self.late:
            self.look()                                     # sys._current_frames()
```

It keeps two names from the stack: the innermost function, and the innermost one from your own package. "JSONDecoder.raw_decode" alone doesn't help. "JSONDecoder.raw_decode, called from your load_config" does.

I gave it four culprits, first called straight from a coroutine, then again through `asyncio.to_thread`:

^ Python 3.15 on an M4 Pro. 3.12 gave the same picture. On a busy machine the times doubled.
| Function | Freeze on the loop | Samples | Freeze from a thread |
|---|---|---|---|
| `time.sleep` in a sync call | 399 ms | 29 | none over 50 ms |
| Python `for` loop | 430 ms | 22 | none over 50 ms |
| Regex with runaway backtracking | 776 ms | **1** | **780 ms** |
| `json.loads` on a big string | 402 ms | **2** | **420 ms** |

**The sample count is a signal.** An ordinary 400 ms freeze gets 20 to 30 samples, and so does a loop that's stuck waiting in `future.result()` or `queue.get()`. The regex got one, because the watcher is a Python thread and couldn't run either while C code held the GIL. So a long freeze with only a sample or two means nothing in Python could run: usually C code holding the GIL, sometimes a garbage collection.

**`to_thread` really fixed one out of four.** The sleep is gone. The regex and the JSON froze the loop just as long as before. The Python loop only looks fixed: no long freeze, but every time my event loop lets go of the GIL, the other thread grabs it and keeps it for a few milliseconds. So I timed something small, 160 bytes to a local socket and back:

^ One round trip while a Python loop runs somewhere. Python 3.12 gave the same picture
| Where the Python loop runs | Typical | Slowest |
|---|---|---|
| Nowhere | 0.07 ms | a few ms |
| In a thread | **19 ms** | 25 to 40 ms |
| In a thread, on a busy machine | 0.1 ms | **70 to 240 ms** |
| In another process | 0.06 ms | 7 to 15 ms |

A normal web request survives 19 ms. Audio that has to go out every 20 ms doesn't, so there I'd use a process.

For the regex and the JSON, the sampler sees the loop waiting and reports the other threads:

```text the same two, called through to_thread
780 ms  1 samples  loop was idle, other threads:
                   prefixmatch (__init__.py:166)  <-  slow_regex (stall-sampler.py:134)
420 ms  2 samples  loop was idle, other threads:
                   JSONDecoder.raw_decode (decoder.py:374)  <-  big_json (stall-sampler.py:138)
```

It's a bit less reliable than `faulthandler` here. In two rounds of the same test it named the function in 56 and 59 of 60 freezes that came from a thread. In the rest, the thread had already moved on by the time anybody could look.

## Which calls freeze the loop from a thread

"C code" is too vague to be useful. Some of it lets go of the GIL and some doesn't, so I timed a few common ones:

^ Called from a thread, Python 3.15. How long the call takes, and how long the loop was stuck
| Call | Takes | Loop frozen |
|---|---|---|
| `json.loads`, 35 MB | 350 ms | 303 ms |
| `json.dumps`, same data | 129 ms | 125 ms |
| `pickle.loads`, same data | 157 ms | 124 ms |
| `re` with a runaway pattern | 757 ms | 756 ms |
| `csv.reader`, 1.5 million rows already in memory | 243 ms | 214 ms |
| `sorted` on a very long string | 1,738 ms | 1,709 ms |
| `hashlib.sha256`, 150 MB | 55 ms | **1 ms** |
| `zlib.compress` | 184 ms | **1 ms** |
| `bz2.compress` | 696 ms | **1 ms** |

Hashing and compressing let go. Parsing, pickling, matching and sorting don't.

Look at the sizes before you worry, though. JSON is about 10 ms per MB here, so a normal request body is nothing. You get hurt by the big file, the big cache, and the pattern that explodes on one strange input. For anything outside the standard library, put your call into [the script](/notes/gil-escape.py) and see.

## Another process helps, if little has to travel

The next piece of advice is always "then use a process". I believed that until I measured it:

^ Longest freeze of the loop, by where the work runs. Python 3.15, median of 5
| Work | Thread | Process | Subinterpreter |
|---|---|---|---|
| Runaway regex | 773 ms | 1 ms | 1 ms |
| Parse 35 MB of JSON, return **all of it** | 316 ms | **263 ms** | **263 ms** |
| Parse 35 MB of JSON, return its length | 351 ms | 1 ms | 1 ms |

The middle row is the trap. The parsing happens somewhere else, but then the whole result has to come home. It gets pickled over there and unpickled here, and unpickling holds the GIL in your main process. You've moved the freeze, not removed it. The way out has the same trap: sending the 600,000 parsed rows over froze the loop for hundreds of milliseconds too. The same data as one raw string took 1 to 3, because there's nothing to take apart.

So do the whole job over there. Send a path or raw bytes, then parse, filter, add up, and send back the ten fields you need.

Subinterpreters came with [Python 3.14](https://docs.python.org/3/library/concurrent.futures.html#interpreterpoolexecutor): each one has its own GIL, inside the same process. Same rule about big results, and many third-party extensions don't work in them yet. A free-threaded build has no GIL to hold, but importing an extension that isn't ready for it [can switch the GIL back on](https://docs.python.org/3/howto/free-threading-python.html).

## What to do with the name

^ Fix by type
| What it is | What works |
|---|---|
| Blocking wait: sync HTTP, file, database driver | An async client, or `asyncio.to_thread` |
| Python loop | A process. `to_thread` avoids the long freeze, but everything small on the loop gets slower |
| Runaway regex | Fix the regex. Making one quantifier possessive (`(a++)+$`, Python 3.11 or newer) took mine from 757 ms to under 0.1 |
| C code that holds the GIL | A process that gets and returns little, smaller pieces, or do it at startup |
| First-use cost: imports, model loading, compiling | Warm it up at startup, before the server says it's ready |

That last row was the big one for me. Things that are slow once, on the first unlucky call, hide in every average. Loading the worst two at startup took the longest freeze from seconds to a couple of hundred milliseconds.

## What the other tools miss

- **`PYTHONASYNCIODEBUG=1`** logs every callback that takes [over 100 ms](https://docs.python.org/3/library/asyncio-dev.html). It only times callbacks. When my thread went straight into the regex, it logged five out of five, but blamed the coroutine that had called `to_thread`. When the regex started 100 ms later, the loop was already waiting, no callback was slow, and it logged none of five freezes of over 700 ms.
- **Ruff's [`ASYNC` rules](https://docs.astral.sh/ruff/rules/#flake8-async-async)** find `time.sleep` and sync HTTP calls in a coroutine without running anything. Put the same `time.sleep` in a normal helper function and call that, and Ruff says nothing. Still worth having on.
- **`py-spy dump --pid`** reads the process [from outside](https://github.com/benfred/py-spy), so the GIL can't hide anything. You have to be there while it's frozen. It needs root on a Mac and usually on Linux, and `SYS_PTRACE` in a container.
- **Python 3.15's [sampling profiler](https://docs.python.org/3.15/library/profiling.sampling.html)** attaches to a running process too, and tells you for each thread if it has the GIL or waits for it. It needs the same permissions.

## Limits

- "Other threads" lists all of them. With 40 threads you'll have to look for the odd one out.
- `sys._current_frames()` is meant for debugging, and the docs warn that a frame can be out of date by the time you read it.
- "Idle" needs care, if you write your own. My first version looked only at the innermost frame, so when the loop itself was stuck in `future.result()`, it said "idle" and blamed an innocent thread. What works: walk outwards. If you reach asyncio's own loop code before any other file, the loop is between two callbacks. If another file comes first, something is running or waiting in there.
- If no thread looks busy, suspect the machine: a container hitting its CPU limit, or swap.
- The sampler costs one coroutine and one thread that wakes 100 times a second. I've only run it in load tests, so measure it before you leave it on in production.
- The 50 ms limit fits audio. For a normal web API, 100 or 200 is fine.

Two files, standard library only: [stall-sampler.py](/notes/stall-sampler.py) is the sampler with its demo, and [gil-escape.py](/notes/gil-escape.py) prints the other three tables for your machine.

## Sources

- [Python docs: developing with asyncio](https://docs.python.org/3/library/asyncio-dev.html)
- [Python docs: faulthandler](https://docs.python.org/3/library/faulthandler.html)
- [Python docs: asyncio command-line tools](https://docs.python.org/3/library/asyncio-tools.html)
- [Python docs: InterpreterPoolExecutor](https://docs.python.org/3/library/concurrent.futures.html#interpreterpoolexecutor)
- [Python docs: free threading](https://docs.python.org/3/howto/free-threading-python.html)
- [Python 3.15 docs: sampling profiler](https://docs.python.org/3.15/library/profiling.sampling.html)
- [py-spy](https://github.com/benfred/py-spy)
- [Ruff: flake8-async rules](https://docs.astral.sh/ruff/rules/#flake8-async-async)
