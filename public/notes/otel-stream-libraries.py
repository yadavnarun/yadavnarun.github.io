#!/usr/bin/env python3
"""Do the Anthropic SDK, Pydantic AI and Starlette leave later spans under the right parent?

    pip install anthropic pydantic-ai-slim starlette opentelemetry-sdk     (Python 3.11+)
    python otel-stream-libraries.py

No API calls: Anthropic talks to a fake server on 127.0.0.1 with a dummy key, Pydantic AI
uses its own FunctionModel, Starlette is called in memory. All replies are made up.
The case "Pydantic AI in my own generator, break" also prints a long traceback: expected.
"""
import asyncio
import json
import logging
import os
import threading
from contextlib import aclosing
from importlib.metadata import version
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

for name in list(os.environ):            # no proxy and no real key can get in the way
    if "proxy" in name.lower() or name.startswith(("ANTHROPIC_", "LOGFIRE_", "OTEL_")):
        del os.environ[name]

import anthropic
from opentelemetry import context, trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from pydantic_ai import Agent
from pydantic_ai.capabilities import Instrumentation
from pydantic_ai.models.function import FunctionModel
from pydantic_ai.models.instrumented import InstrumentationSettings
from starlette.responses import StreamingResponse

memory = InMemorySpanExporter()
provider = TracerProvider()
provider.add_span_processor(SimpleSpanProcessor(memory))
trace.set_tracer_provider(provider)
span = provider.get_tracer("app").start_as_current_span
lines = []
log = logging.getLogger("opentelemetry.context")
log.addFilter(lambda record: bool(lines.append(1)))


def tool():
    with span("tool"):
        pass


# ---- Anthropic SDK: its spans are built in ------------------------------------------------

EVENTS = [
    {"type": "message_start", "message": {"id": "msg_1", "type": "message", "role": "assistant", "content": [],
     "model": "made-up", "stop_reason": None, "stop_sequence": None, "usage": {"input_tokens": 1, "output_tokens": 1}}},
    {"type": "content_block_start", "index": 0, "content_block": {"type": "text", "text": ""}},
    *[{"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": t}} for t in "abcdef"],
    {"type": "content_block_stop", "index": 0},
    {"type": "message_delta", "delta": {"stop_reason": "end_turn", "stop_sequence": None}, "usage": {"output_tokens": 6}},
    {"type": "message_stop"},
]


class Fake(BaseHTTPRequestHandler):
    def do_POST(self):
        self.rfile.read(int(self.headers["content-length"]))
        self.send_response(200)
        self.send_header("content-type", "text/event-stream")
        self.end_headers()
        try:
            for e in EVENTS:
                self.wfile.write(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n".encode())
        except OSError:                  # the client stopped reading, that's the test
            pass

    def log_message(self, *args):
        pass


server = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
threading.Thread(target=server.serve_forever, daemon=True).start()
setup = dict(api_key="dummy", base_url=f"http://127.0.0.1:{server.server_port}", max_retries=0)
ask = dict(model="made-up", max_tokens=10, messages=[{"role": "user", "content": "hi"}])


async def anthropic_async():
    client = anthropic.AsyncAnthropic(**setup)
    stream = await client.messages.create(stream=True, **ask)
    async for _ in stream:
        break
    tool()


async def anthropic_sync():
    stream = anthropic.Anthropic(**setup).messages.create(stream=True, **ask)
    for _ in stream:
        break
    tool()


async def anthropic_wrapped():
    async def text():
        async with anthropic.AsyncAnthropic(**setup).messages.stream(**ask) as stream:
            async for t in stream.text_stream:
                yield t

    async for _ in text():
        break
    tool()


# ---- Pydantic AI --------------------------------------------------------------------------

async def reply(messages, info):
    for t in ("a ", "b ", "c ", "d "):
        await asyncio.sleep(0)
        yield t


agent = Agent(FunctionModel(stream_function=reply), name="demo",
              capabilities=[Instrumentation(settings=InstrumentationSettings(tracer_provider=provider))])


async def pydantic_events():
    async with agent.run_stream_events("hi") as events:
        async for _ in events:
            break
    tool()


async def pydantic_stream():
    async with agent.run_stream("hi") as result:
        async for _ in result.stream_text(delta=True, debounce_by=None):
            break
    tool()


async def pydantic_text():               # the usual helper for an endpoint: yield inside `async with`
    async with agent.run_stream("hi") as result:
        async for t in result.stream_text(delta=True, debounce_by=None):
            yield t


async def pydantic_wrapped():
    async for _ in pydantic_text():
        break
    tool()


async def pydantic_wrapped_aclosing():
    async with aclosing(pydantic_text()) as stream:
        async for _ in stream:
            break
    tool()


# ---- Starlette: a sync generator is read through a thread pool ------------------------------

def body():
    with span("llm-stream"):
        yield "a"
        with span("inner"):
            pass
        yield "b"


def body_per_step():
    s = provider.get_tracer("app").start_span("llm-stream")
    ctx = trace.set_span_in_context(s)

    def step(f, *args):
        token = context.attach(ctx)
        try:
            return f(*args)
        finally:
            context.detach(token)

    def tokens():
        yield "a"
        with span("inner"):
            pass
        yield "b"

    stream = tokens()
    try:
        while (item := step(next, stream, None)) is not None:
            yield item
    finally:
        stream.close()
        s.end()


async def starlette_full(make=body):
    async def send(message):
        pass
    await StreamingResponse(make())({"type": "http", "asgi": {"spec_version": "2.4"}}, None, send)
    tool()


async def starlette_per_step():
    await starlette_full(body_per_step)


CASES = [
    ("Anthropic, sync, break", anthropic_sync),
    ("Anthropic, async, break", anthropic_async),
    ("Anthropic in my own generator, break", anthropic_wrapped),
    ("Pydantic AI, run_stream_events, break", pydantic_events),
    ("Pydantic AI, run_stream, break", pydantic_stream),
    ("Pydantic AI in my own generator, break", pydantic_wrapped),
    ("  the same with aclosing", pydantic_wrapped_aclosing),
    ("Starlette, sync generator, read to the end", starlette_full),
    ("  the same, attached per step", starlette_per_step),
]


async def main(case):
    with span("request"):
        await case()


if __name__ == "__main__":
    print(", ".join(f"{p} {version(p)}" for p in
                    ("anthropic", "pydantic-ai-slim", "starlette", "opentelemetry-api", "opentelemetry-sdk")))
    for title, case in CASES:
        memory.clear()
        lines.clear()
        asyncio.run(main(case))
        done = sorted(memory.get_finished_spans(), key=lambda s: s.start_time)
        names = {s.context.span_id: s.name for s in done}
        print(f"{title}   [log lines: {len(lines)}]")
        for s in done:
            print(f"    {s.name} -> {names.get(s.parent.span_id, '?') if s.parent else '-'}")
