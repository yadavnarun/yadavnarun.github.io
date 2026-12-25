#!/usr/bin/env python3
"""Which OpenTelemetry span ends up under which parent when an LLM stream stops early?

    pip install opentelemetry-sdk            (Python 3.11+)
    python otel-stream-parents.py            seven ways to trace a stream, 13 ways it can end
    python otel-stream-parents.py --spans    the same, plus every span with its real parent

Runs in memory with a made-up token stream: no network, nothing exported.

Every case runs inside a span "request" and makes a span "tool" when the stream is over.
"inner" is a span made while the stream produces its second token. What a cell says:
    ok            tool is under request, inner is under llm-stream, no log line
    TOOL MISFILED tool went under the stream's span
    inner lost    inner is not under the stream's span
    log           OpenTelemetry logged "Failed to detach context"
    late          llm-stream was still open when tool started
"""
import asyncio
import contextvars
import gc
import logging
import sys
import threading
from contextlib import aclosing, closing, contextmanager, nullcontext

from opentelemetry import context, trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

memory = InMemorySpanExporter()
provider = TracerProvider()
provider.add_span_processor(SimpleSpanProcessor(memory))
tracer = provider.get_tracer("test")
logged = []


class Collect(logging.Handler):
    def emit(self, record):
        logged.append(record.getMessage())


logging.getLogger("opentelemetry.context").addHandler(Collect())
logging.getLogger("opentelemetry.context").propagate = False


def work(name):
    with tracer.start_as_current_span(name):
        pass


# ---- the made-up model stream ------------------------------------------------------------

def tokens(fail=False):
    for i in range(4):
        if i == 1:
            work("inner")
            if fail:
                raise ConnectionError("made-up provider error")
        yield i


async def atokens(fail=False, slow=False):
    for i in range(4):
        if i == 1:
            work("inner")
            if slow:
                await asyncio.sleep(60)
            if fail:
                raise ConnectionError("made-up provider error")
        await asyncio.sleep(0)
        yield i


# ---- ways to trace it --------------------------------------------------------------------

def current(**kw):                       # a yield inside start_as_current_span
    with tracer.start_as_current_span("llm-stream"):
        yield from tokens(**kw)


async def acurrent(**kw):
    with tracer.start_as_current_span("llm-stream"):
        async for t in atokens(**kw):
            yield t


@contextmanager
def quiet_span(name):                    # the same, but the failed detach is swallowed
    span = tracer.start_span(name)
    token = context.attach(trace.set_span_in_context(span))
    try:
        yield span
    finally:
        try:
            context._RUNTIME_CONTEXT.detach(token)
        except ValueError:
            pass
        span.end()


def quiet(**kw):
    with quiet_span("llm-stream"):
        yield from tokens(**kw)


async def aquiet(**kw):
    with quiet_span("llm-stream"):
        async for t in atokens(**kw):
            yield t


def traced(stream, name="llm-stream"):   # the fix: current only while a token is being made
    span = tracer.start_span(name)
    ctx = trace.set_span_in_context(span)

    def step(func, *args):
        nonlocal ctx
        token = context.attach(ctx)
        try:
            return func(*args)
        finally:
            ctx = context.get_current()  # keep what the stream itself made current
            context.detach(token)

    try:
        while True:
            try:
                item = step(next, stream)
            except StopIteration:
                return
            yield item
    except Exception as exc:
        span.record_exception(exc)
        span.set_status(trace.StatusCode.ERROR)
        raise
    finally:
        try:
            step(stream.close)
        finally:
            span.end()


async def atraced(stream, name="llm-stream"):
    span = tracer.start_span(name)
    ctx = trace.set_span_in_context(span)

    async def step(func, *args):
        nonlocal ctx
        token = context.attach(ctx)
        try:
            return await func(*args)
        finally:
            ctx = context.get_current()  # keep what the stream itself made current
            context.detach(token)

    try:
        while True:
            try:
                item = await step(anext, stream)
            except StopAsyncIteration:
                return
            yield item
    except Exception as exc:
        span.record_exception(exc)
        span.set_status(trace.StatusCode.ERROR)
        raise
    finally:
        try:
            # an SDK's stream object may only have close()
            await step(getattr(stream, "aclose", None) or stream.close)
        finally:
            span.end()


def per_step(**kw):
    return traced(tokens(**kw))


def aper_step(**kw):
    return atraced(atokens(**kw))


def around(**kw):                        # the fix around a library that yields inside its span
    return traced(library(**kw))


def aaround(**kw):
    return atraced(alibrary(**kw))


def library(**kw):
    with tracer.start_as_current_span("library"):
        yield from tokens(**kw)


async def alibrary(**kw):
    with tracer.start_as_current_span("library"):
        async for t in atokens(**kw):
            yield t


def never(**kw):                         # never current
    span = tracer.start_span("llm-stream")
    try:
        yield from tokens(**kw)
    finally:
        span.end()


async def anever(**kw):
    span = tracer.start_span("llm-stream")
    try:
        async for t in atokens(**kw):
            yield t
    finally:
        span.end()


# ---- ways it can end. `close` is closing/aclosing, or leave_open, which does nothing ------

class leave_open(nullcontext):
    pass


def s_full(make, close):
    with close(make()) as stream:
        for _ in stream:
            pass
    work("tool")


def first(make, close):                  # read one token, nothing else holds the generator
    if close is leave_open:
        for _ in make():
            return
    with close(make()) as stream:
        for _ in stream:
            return


def s_break(make, close):
    first(make, close)
    work("tool")


def s_break_held(make, close):           # a variable still holds it
    stream = make()
    with close(stream):
        for _ in stream:
            break
    work("tool")


def s_provider_error(make, close):
    try:
        with close(make(fail=True)) as stream:
            for _ in stream:
                pass
    except ConnectionError:
        pass
    work("tool")


def s_loop_error(make, close):
    try:
        if close is leave_open:
            for _ in make():
                raise ValueError("bug in my loop")
        with close(make()) as stream:
            for _ in stream:
                raise ValueError("bug in my loop")
    except ValueError:
        pass
    work("tool")


def s_gc(make, close):                   # in a reference cycle, collected in another thread
    box = {"stream": make()}
    box["self"] = box
    with close(box["stream"]):
        for _ in box["stream"]:
            break
    del box
    work("tool")
    thread = threading.Thread(target=gc.collect)
    thread.start()
    thread.join()


def s_relay(make, close):                # a function in between passes the tokens on
    def relay():
        for t in make():
            yield t

    first(relay, close)
    work("tool")


def s_own_span(make, close):             # the loop sits in a span of its own
    with tracer.start_as_current_span("answer"):
        first(make, close)
    work("tool")


def s_split(make, close):                # every step in a copied context, like a thread pool
    stream = make()

    def step(f, *args):
        return contextvars.copy_context().run(f, *args)

    while step(next, stream, None) is not None:
        pass
    if close is not leave_open:
        step(stream.close)
    work("tool")


async def a_full(make, close):
    async with close(make()) as stream:
        async for _ in stream:
            pass
    work("tool")


async def a_break(make, close):
    if close is leave_open:
        async for _ in make():
            break
    else:
        async with close(make()) as stream:
            async for _ in stream:
                break
    work("tool")


async def a_break_held(make, close):
    stream = make()
    async with close(stream):
        async for _ in stream:
            break
    work("tool")


async def a_provider_error(make, close):
    try:
        async with close(make(fail=True)) as stream:
            async for _ in stream:
                pass
    except ConnectionError:
        pass
    work("tool")


async def a_loop_error(make, close):
    stream = make()
    try:
        async with close(stream):
            async for _ in stream:
                raise ValueError("bug in my loop")
    except ValueError:
        pass
    work("tool")


async def a_cancel_waiting(make, close):  # the timeout hits while waiting for a token
    try:
        async with asyncio.timeout(0.05):
            async with close(make(slow=True)) as stream:
                async for _ in stream:
                    pass
    except TimeoutError:
        pass
    work("tool")


async def a_cancel_loop(make, close):    # the timeout hits while the loop handles a token
    stream = make()
    try:
        async with asyncio.timeout(0.05):
            async with close(stream):
                async for _ in stream:
                    await asyncio.sleep(60)
    except TimeoutError:
        pass
    work("tool")


async def a_gc(make, close):             # in a reference cycle, collected in another task
    box = {"stream": make()}
    box["self"] = box
    async with close(box["stream"]):
        async for _ in box["stream"]:
            break
    del box
    work("tool")

    async def collect():
        gc.collect()

    await asyncio.create_task(collect())


async def a_relay(make, close):
    async def relay():
        async for t in make():
            yield t

    stream = relay()
    async with close(stream):
        async for _ in stream:
            break
    work("tool")


async def a_own_span(make, close):
    with tracer.start_as_current_span("answer"):
        stream = make()
        async with close(stream):
            async for _ in stream:
                break
    work("tool")


async def a_own_task(make, close):       # a task that does nothing else reads the stream
    async def read():
        stream = make()
        async with close(stream):
            async for _ in stream:
                break

    await asyncio.create_task(read())
    work("tool")


async def a_split_mine(make, close):     # this task takes one token, a new task the rest
    stream = make()
    await anext(stream)

    async def rest():
        async with close(stream):
            async for _ in stream:
                pass

    await asyncio.create_task(rest())
    work("tool")


async def a_split_each(make, close):     # a new task for every token
    stream = make()

    async def step():
        return await anext(stream, None)

    while await asyncio.create_task(step()) is not None:
        pass
    if close is not leave_open:
        await stream.aclose()
    work("tool")


CASES = [
    ("read to the end", s_full, a_full),
    ("provider raises mid-stream", s_provider_error, a_provider_error),
    ("cancelled while waiting for a token", None, a_cancel_waiting),
    ("break", s_break, a_break),
    ("break, a variable holds the stream", s_break_held, a_break_held),
    ("my loop raises", s_loop_error, a_loop_error),
    ("cancelled while my loop is busy", None, a_cancel_loop),
    ("break, closed by garbage collector", s_gc, a_gc),
    ("break, with a relay in between", s_relay, a_relay),
    ("break, loop in a span of its own", s_own_span, a_own_span),
    ("break, loop in a task of its own", None, a_own_task),
    ("started here, finished elsewhere", None, a_split_mine),
    ("every step runs elsewhere", s_split, a_split_each),
]

WAYS = [
    ("1. yield inside start_as_current_span", current, acurrent, False),
    ("2. the same, caller uses closing/aclosing", current, acurrent, True),
    ("3. like 1, with the detach error swallowed", quiet, aquiet, False),
    ("4. attach and detach around each step", per_step, aper_step, False),
    ("5. like 4, caller uses closing/aclosing", per_step, aper_step, True),
    ("6. never current", never, anever, False),
    ("7. like 5, around a library that does 1", around, aaround, True),
]


def run(case, make, close):
    memory.clear()
    logged.clear()
    if asyncio.iscoroutinefunction(case):
        async def main():
            with tracer.start_as_current_span("request"):
                await case(make, close)
        asyncio.run(main())
    else:
        def main():
            with tracer.start_as_current_span("request"):
                case(make, close)
        contextvars.copy_context().run(main)
    gc.collect()
    spans = sorted(memory.get_finished_spans(), key=lambda s: s.start_time)
    names = {s.context.span_id: s.name for s in spans}
    parent = {s.name: names.get(s.parent.span_id, "?") if s.parent else "nothing" for s in spans}
    at = {s.name: s for s in spans}
    notes = []
    if parent["tool"] != "request":
        notes.append("TOOL MISFILED")
    if parent.get("inner", "llm-stream") not in ("llm-stream", "library"):
        notes.append("inner lost")
    if logged:
        notes.append("log")
    if at["llm-stream"].end_time > at["tool"].start_time:
        notes.append("late")
    return ", ".join(notes) or "ok", parent


def main():
    for title, make, amake, use_close in WAYS:
        print(f"\n{title}\n  {'':37}{'sync':27}async")
        for name, s_case, a_case in CASES:
            sync = run(s_case, make, closing if use_close else leave_open) if s_case else ("-", {})
            asyn = run(a_case, amake, aclosing if use_close else leave_open)
            print(f"  {name:37}{sync[0]:27}{asyn[0]}")
            if "--spans" in sys.argv:
                for kind, (_, parent) in (("sync", sync), ("async", asyn)):
                    if parent:
                        print(f"      {kind:6}" + "  ".join(f"{k} -> {v}" for k, v in parent.items()))


if __name__ == "__main__":
    main()
