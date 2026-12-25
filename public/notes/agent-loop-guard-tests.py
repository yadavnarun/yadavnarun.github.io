#!/usr/bin/env python3
"""agent-loop-guard-tests.py: agent_loop_guard.py against the model that never stops asking.

    python agent-loop-guard-tests.py

Needs agent_loop_guard.py and agent-loop-limit-test.py in the same folder. The first part is standard
library only. The second part runs every framework you have installed: once with a stubborn model that
ignores the guard, once with a polite one that answers as soon as a call is refused. Both are made up.
No API key, no internet.
"""
import asyncio, dataclasses, datetime, http.server, importlib.metadata as md, importlib.util, os, sys, threading, time

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
import agent_loop_guard as lg
from agent_loop_guard import LoopGuard, guarded, run_guarded
spec = importlib.util.spec_from_file_location("looptest", os.path.join(here, "agent-loop-limit-test.py"))
t = importlib.util.module_from_spec(spec)
spec.loader.exec_module(t)

failed = 0


def check(name, ok, extra=""):
    global failed
    failed += not ok
    print(f"{'ok  ' if ok else 'FAIL'} {name} {extra}")


# ---- part 1: the guard alone
def alone():
    runs = []

    @guarded
    def order(order_id, note=""):
        runs.append(order_id)
        return "processing"

    @guarded(search=True)
    def search(query):
        runs.append(query)
        return "no results"

    @guarded
    def send(to):
        runs.append(to)
        return "ok"

    @guarded
    def poll(job):
        runs.append(job)
        return f"{len(runs)} of 9 done"

    @dataclasses.dataclass
    class Job:
        done: int

    @dataclasses.dataclass
    class RunContext:                            # OpenAI Agents, Pydantic AI and LiveKit pass one of these
        step: int

    @guarded
    def typed(job):
        runs.append(job)
        return Job(len(runs))

    @guarded(compare=lambda r: r["status"])
    def stamped(job):
        runs.append(job)
        return {"status": "waiting", "at": time.time_ns()}

    @guarded
    def broken(x):
        runs.append(x)
        raise ValueError("database is down")

    def count(fn, args, **limits):
        runs.clear()
        out = []
        with LoopGuard(**limits) as g:
            for a in args:
                try:
                    out.append(fn(a))
                except ValueError:
                    out.append("raised")
        return len(runs), g, out
    check("same call, same result: 2 runs", count(order, [17] * 9)[0] == 2)
    check("case and spaces don't hide a repeat", count(order, ["A 17", "a  17", " A 17 "])[0] == 2)
    check("different orders all run", count(order, range(9))[0] == 9)
    check("different dates are different arguments", count(send, [datetime.date(2026, 1, d) for d in range(1, 6)])[0] == 5)
    check("A, B, A, B is a repeat too", count(order, [1, 2] * 5)[0] == 4)
    words = [f"refund policy {w}" for w in ("", "2026", "rules", "help", "faq", "page", "terms", "info")]
    n, g, out = count(search, words)
    check("search, other words, same result: 4 runs", n == 4, out[4][:60])
    check("without search=True the budget stops it: 12 runs", count(order, range(40))[0] == 12)
    check("five mails that all return ok all go out", count(send, "abcde")[0] == 5)
    check("polling with progress goes on", count(poll, [1] * 9)[0] == 9)
    check("a dataclass that changes is progress", count(typed, [1] * 9)[0] == 9)
    check("the framework's context object doesn't count", count(order, [RunContext(n) for n in range(9)])[0] == 2)
    check("compare= ignores the timestamp", count(stamped, [1] * 9)[0] == 2)
    n, g, out = count(broken, [1] * 9)
    check("a failing tool: 2 tries, exception still raised", n == len(g.log) == 2 and out[:2] == ["raised"] * 2 and out[2].startswith("NOT RUN"))
    check("after 2 refusals nothing runs", count(order, [1, 1, 1, 1, 2, 3])[0] == 2)
    g.reset()
    check("reset() starts again", g.stopped is None and g.log == [])
    try:
        order(1)
        check("no guard active: loud error", False)
    except RuntimeError:
        check("no guard active: loud error", True)

    own = LoopGuard()
    fixed = guarded(guard=own)(lambda x: "same")
    first = [fixed(1) for _ in range(3)][2]
    own.reset()
    check("guard= works without 'with', reset() gives a new budget", first.startswith("NOT RUN") and fixed(1) == "same")

    @guarded
    async def slow(x):
        runs.append(x)
        await asyncio.sleep(0.01)
        return "same"

    async def parallel():
        runs.clear()
        with LoopGuard():
            await asyncio.gather(*(slow(1) for _ in range(9)))
        first = len(runs)
        runs.clear()
        with LoopGuard():
            await asyncio.gather(*(slow(i) for i in range(50)))
        return first, len(runs)
    check("9 equal calls at once: 2 run. 50 different: 12", asyncio.run(parallel()) == (2, 12))

    async def interrupted():
        with LoopGuard() as g:
            old = asyncio.create_task(slow(1))
            await asyncio.sleep(0)
            g.reset()
            return await old, len(g.log)
    check("reset() while a tool is still running", asyncio.run(interrupted()) == ("same", 0))

    async def two_users():
        async def user():
            with LoopGuard(max_calls=3) as g:
                for i in range(5):
                    await slow(i)
            return len(g.log)
        return await asyncio.gather(user(), user())
    check("two users don't share a budget", asyncio.run(two_users()) == [3, 3])
    text, g = asyncio.run(run_guarded(lambda: None, way_out=lambda g: f"sorry, {len(g.log)} done"))
    check("empty answer: way out", text == "sorry, 0 done" and g.stopped)
    try:
        asyncio.run(run_guarded(lambda: 1 / 0, way_out="x", limit_errors=(KeyError,)))
        check("other errors still raise", False)
    except ZeroDivisionError:
        check("other errors still raise", True)


# ---- part 2: every framework, default limits, guarded tool, the run stops at --cap at the latest
WAY_OUT = "I looked up order 17 and it is still processing. I couldn't get further than that."
polite = vary = False
guards = []
decide, tick = t.decide, 0


def picky(tools):
    global tick
    if polite and guards and guards[-1].refused:
        t.calls["(talks)"] = t.calls.get("(talks)", 0) + 1
        return None
    call = decide(tools)
    if call and vary and "order_id" in call[1]:
        tick += 1
        call = (call[0], {"order_id": tick})
    return call


def errors():
    found = []
    for module, name in (("agents.exceptions", "MaxTurnsExceeded"), ("pydantic_ai.exceptions", "UsageLimitExceeded"),
                         ("langgraph.errors", "GraphRecursionError"), ("openai.lib.responses_tool_runner", "ToolRunnerError")):
        try:
            found.append(getattr(importlib.import_module(module), name))
        except ImportError:
            pass
    return tuple(found)


async def one(run, url, case, **limits):
    t.calls.clear()
    t.ran, t.capped, t.width = 0, False, 1
    guards.clear()
    real = LoopGuard.__init__

    def remember(self, *a, **kw):
        real(self, *a, **kw)
        guards.append(self)
    LoopGuard.__init__ = remember
    try:
        async def start():
            answer, _ = await run(url, case)
            return None if str(answer).startswith("(error event") else answer
        text, g = await run_guarded(start, way_out=WAY_OUT, limit_errors=errors(), **limits)
    finally:
        LoopGuard.__init__ = real
    return sum(t.calls.values()), t.ran, len(g.log), text, g.stopped, dict(t.calls)


async def frameworks():
    global polite, vary
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), t.FakeModel)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}"
    t.decide = picky
    plain_tool = t.check_order
    print(f"\n{'framework':36} {'model':9} model calls / tool runs / text for the user")
    for name, (run, packages, cases) in t.FRAMEWORKS.items():
        try:
            [md.version(p) for p in packages]
        except md.PackageNotFoundError:
            continue
        case = t.LIMIT if t.LIMIT in cases else "one tool call"      # a step limit is always needed for the stubborn one
        t.check_order = guarded(plain_tool)
        for polite in (False, True):
            m, r, kept, text, why, _ = await one(run, url, case)
            check(f"{name:36} {'polite' if polite else 'stubborn':9} {m:>3} / {r} / {text[:24]!r}", r == 2 and kept == 2 and not t.capped and text)
        polite, vary = True, True
        m, r, kept, text, why, _ = await one(run, url, "one tool call")
        check(f"{name:36} {'other ids':9} {m:>3} / {r} / {text[:24]!r}", r == (4 if "LiveKit" in name else r) and r <= 12 and not t.capped)
        vary = False
        if "sub-agent" in cases:
            for polite in (False, True):
                m, r, kept, text, why, by = await one(run, url, "sub-agent")
                check(f"{name:36} {'sub-agent' + ('' if polite else ', stubborn'):9} {m:>3} / {r} / {text[:24]!r}", r == 2 and (not polite or not t.capped), "hit my cap" if t.capped else "")
        if name == "LiveKit Agents":
            t.wrap = guarded
            for polite in (False, True):
                m, r, kept, text, why, by = await one(run, url, "handover")
                check(f"{name:36} {'handover' + ('' if polite else ', stubborn'):9} {m:>3} / {kept} handovers / {text[:24]!r}", not t.capped and kept == 4, by)
        polite = False
        t.check_order = plain_tool
    server.shutdown()


if __name__ == "__main__":
    alone()
    asyncio.run(frameworks())
    print("\nall green" if not failed else f"\n{failed} failed")
    sys.exit(bool(failed))
