#!/usr/bin/env python3
"""How far does one abandoned stream leak? Prints the parent of the spans that come after it.

    pip install opentelemetry-sdk
    python otel-next-request.py

In memory, made-up tokens, no network. Python 3.10+. The stack trace is switched off;
the count of "Failed to detach context" lines is printed instead.
"""
import asyncio
import logging

from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

memory = InMemorySpanExporter()
provider = TracerProvider()
provider.add_span_processor(SimpleSpanProcessor(memory))
span = provider.get_tracer("test").start_as_current_span
lines = []
log = logging.getLogger("opentelemetry.context")
log.addFilter(lambda record: bool(lines.append(1)))      # count it, print nothing


async def allm():
    with span("llm-stream"):
        yield "Hel"
        yield "lo"


def llm():
    with span("llm-stream"):
        yield "Hel"
        yield "lo"


async def inside_a_request():
    """The stream is abandoned inside a request that has its own span."""
    with span("request 1"):
        async for _ in allm():
            break
    for n in (2, 3):
        with span(f"request {n}"):
            pass


async def outside_any_span():
    """The stream is abandoned where no span is open, then the same task goes on."""
    async for _ in allm():
        break
    for n in (1, 2, 3):
        with span(f"request {n}"):
            pass


async def closed_too_late():
    """A sync stream is kept, and closed when the next request is already running."""
    with span("request 1"):
        stream = llm()
        next(stream)
    with span("request 2"):
        with span("tool A"):
            pass
        stream.close()
        with span("tool B"):
            pass


for case in (inside_a_request, outside_any_span, closed_too_late):
    memory.clear()
    lines.clear()
    asyncio.run(case())
    done = sorted(memory.get_finished_spans(), key=lambda s: s.start_time)
    names = {s.context.span_id: s.name for s in done}
    print(f"\n{case.__doc__}")
    for s in done:
        print(f"  {s.name:11} under {names[s.parent.span_id] if s.parent else '-':11} trace {[*dict.fromkeys(x.context.trace_id for x in done)].index(s.context.trace_id) + 1}")
    print(f"  log lines: {len(lines)}")
