---
name: The span that never let go
kind: Debugging
short: What "Failed to detach context" means when you stream from an LLM, when you can ignore it, and when it files your next spans under a stream you already dropped.
metaTitle: OpenTelemetry "Failed to detach context" in LLM Streaming
metaDesc: The log line itself is harmless. The span it leaves active isn't. 13 ways a stream can end, tested sync and async, with the real parent of each span.
h1: "Failed to detach context" when you stream from an LLM: harmless or not?
published: 2026-12-25
updated: 2026-12-25
order: 37
group: Engineering
services: llm-application-development, architecture-review
related: asyncio-event-loop-blocked, llm-stream-cut-off-no-error, voice-agent-latency-wrong-span, ai-agent-traces-customer-data-default-settings, mcp-attempted-to-exit-cancel-scope-different-task
---

A generator made its span current, and somebody else had to clean up after it. The cleanup failed, so that span is still current where you started reading. If nothing else runs in that task, ignore the log line. If you leave an async stream early (a `break`, an error in your loop, a timeout) and your code goes on, the next spans land under it. Close the stream with `aclosing`, and never hold a span across a `yield`.

## What I tested

I streamed made-up tokens through a traced generator, ended the stream in 13 different ways, then opened a span called `tool`. It should sit under `request`. In the worst cases it sat under `llm-stream`. No network, an in-memory exporter, and I read the parent from the finished spans.

The generator does what most people write first:

```python the pattern that causes it
async def tokens():
    with tracer.start_as_current_span("llm-stream"):
        async for token in model_stream():
            yield token          # llm-stream is now current in the caller too
```

^ Where the next span landed. "Log" means the line "Failed to detach context" showed up
| How the stream ended | Normal generator | Async generator |
|---|---|---|
| Read to the end | right parent | right parent |
| The provider raises mid-stream | right parent | right parent |
| Cancelled while waiting for a token | n/a | right parent |
| `break` | right parent | **wrong parent**, log |
| `break`, a variable still holds the stream | **wrong parent**, no log | **wrong parent**, log |
| My own loop raises | right parent | **wrong parent**, log |
| Cancelled while my loop handles a token | n/a | **wrong parent**, log |
| `break`, garbage collector closes it from elsewhere | **wrong parent**, log | **wrong parent**, log |
| `break`, another generator passes the tokens on | right parent | **wrong parent**, log |
| `break`, the loop sits in a span of its own | right parent | right parent, log |
| `break`, the loop runs in a task of its own | n/a | right parent, log |
| Started in one task, finished in another | not tested | **wrong parent**, log |
| Every step runs in another task or context | right parent, log, but spans made inside the stream lose theirs | same |

So the log line is a bad alarm. Out of 22 runs, 9 put `tool` under the wrong parent. One of those logged nothing. And four runs logged the error while `tool` was fine.

The core problem isn't my discovery. [Logfire's docs](https://pydantic.dev/docs/logfire/reference/generators/) show the wrong parent after a `break`, for normal and async generators, and Alex Mojaki posted [the shortest async repro](https://github.com/open-telemetry/opentelemetry-python/issues/2606#issuecomment-2102790265) in the OpenTelemetry issue. What I couldn't find was which endings do damage, and which fixes hold.

## What the line means

OpenTelemetry keeps the current span in a Python context variable. `start_as_current_span` sets it and gets a token. On the way out it hands the token back, and that only works in the same context.

A generator runs in the context of whoever reads it. So when yours sets the current span and then yields, it's set in your code too.

Now you `break` out of an async generator. Python can't finish it on the spot, so asyncio [schedules `aclose()` as a new task](https://peps.python.org/pep-0525/). A new task gets a copy of the context. The token doesn't belong to the copy, you get the `ValueError`, and OpenTelemetry [catches and logs it](https://github.com/open-telemetry/opentelemetry-python/blob/main/opentelemetry-api/src/opentelemetry/context/__init__.py):

```text the end of the traceback, shortened
Failed to detach context
  ...
ValueError: <Token var=<ContextVar name='current_context' ...> was created in a different Context
```

The failure happened in that throwaway task. Your task never got its detach at all. That's the part that hurts, and the log doesn't mention it.

A normal generator is different: on CPython, leaving a plain `for` loop with a `break` or an exception closes it right away, in your context, if nothing else holds it. Keep it in a variable and it stays open. No log, because nobody has tried to detach yet.

## How far it leaks

An enclosing span limits it. When that span's `with` ends, it puts back what was there before:

^ Several requests in one task, with one abandoned stream
| Where the stream was abandoned | Later requests | Log lines |
|---|---|---|
| Async, inside a request that has its own span | Fine, each in its own trace | 1 |
| Async, where no span was open | All three under the abandoned `llm-stream`, in one trace | 1 |
| Sync, kept and closed while request 2 runs | The rest of request 2 goes into request 1's trace | 0 |

The middle row is the one to worry about in a long-running task, like a chat session or a worker loop. It's reported from real libraries too. An open OpenInference issue on its Google ADK instrumentation shows [Bob's run nested under Alice's, with Alice's session id](https://github.com/Arize-ai/openinference/issues/4826). Another shows [three Claude Agent SDK turns chained into one trace](https://github.com/Arize-ai/openinference/issues/4874). I read those two and didn't run them.

The last row is the strange one. The token is valid, so the detach works, and "back to before" means back to a request that's already over. [This script](/notes/otel-next-request.py) prints all three.

## When you can ignore it

- **Nothing runs after it in that task.** The stream was the last thing, or it had its own task.
- **The loop sits in its own span,** and you open nothing between the `break` and the end of that span.
- **Every step runs in a copied context.** Starlette does this with a normal generator in `StreamingResponse`: each step [goes through a thread pool](https://github.com/Kludex/starlette/blob/main/starlette/concurrency.py). I got the log line even for a stream that was read to the end, and the next span was fine. But a span made inside the generator after the first `yield` lost its parent, so "harmless" only covers what comes later. [An unanswered OpenTelemetry thread](https://github.com/open-telemetry/opentelemetry-python/discussions/3792) shows a relative of this: merge two traced generators, and one sees a different current span once it resumes after its first `yield`.

Even then, one thing is still off: after a `break` the stream's span ends when something finally closes the generator. So its duration can be wrong. If something keeps holding it, the span isn't exported until that lets go.

## The fix

Two parts. The caller closes the stream:

```python the caller
from contextlib import aclosing        # closing() for a normal generator

async with aclosing(tokens()) as stream:
    async for token in stream:
        if done(token):
            break
```

Python's docs [recommend this](https://docs.python.org/3/library/asyncio-dev.html#close-asynchronous-generators-explicitly) for async generators anyway. And whoever makes the span keeps it current only while a token is being produced, never across the `yield`:

```python the wrapper from otel-stream-parents.py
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
```

I reran every case with every fix:

^ 22 runs per row, normal and async together. "Still open" means the stream's span hadn't ended when the next one started
| Way to trace the stream | Next span under wrong parent | Spans inside the stream lost their parent | Logged | Still open |
|---|---|---|---|---|
| `yield` inside `start_as_current_span` | **9** | 2 | 12 | 10 |
| Same, caller uses `aclosing` | **2** | 2 | 4 | 1 |
| Same, detach error swallowed | **9** | 2 | 0 | 10 |
| Attach per step | 0 | 0 | 0 | 10 |
| Attach per step, caller uses `aclosing` | 0 | 0 | 0 | 1 |
| Span never made current | 0 | 8 | 0 | 10 |
| Attach per step and `aclosing`, around a library that yields inside its own span | 0 | 0 | 4 | 1 |

**`aclosing` alone has two holes.** It closes the generator you hand it. If that one reads another generator with a bare `async for`, the inner one is still abandoned, so every layer needs its own `aclosing`. Strands Agents had [exactly this bug](https://github.com/strands-agents/harness-sdk/issues/5331) (I read the issue, I didn't run it). And it can't help when one task starts the stream and another finishes it.

**Swallowing the error only removes the log.** Same 9 wrong parents, now silent. You'll find versions of this in libraries: Langfuse has [a helper that ignores the failed detach](https://github.com/langfuse/langfuse-python/blob/main/langfuse/_client/propagation.py), and OpenInference's Agno wrapper [skips the detach](https://github.com/Arize-ai/openinference/blob/main/python/instrumentation/openinference-instrumentation-agno/src/openinference/instrumentation/agno/_runs_wrapper.py) when another task closes the stream. I only read those two. It can be the right call when nothing runs afterwards. But a quiet log doesn't mean your trace is right.

**Never making the span current** is the simplest fix, if nothing inside the stream makes spans. If something does, pass the context by hand or they end up one level too high.

**The wrapper also works from outside.** The last row is a library with the bug, wrapped in `atraced`. The log line still showed up in four runs, and every parent was right. Those four are truly harmless.

One change to know about: with the wrapper, spans you open inside your own `async for` body are no longer children of the stream. They go under the request.

There's an open pull request to add [`wrap_generator` and `wrap_async_generator`](https://github.com/open-telemetry/opentelemetry-python/pull/6072) to OpenTelemetry itself, built on the same idea. When I read it on 2026-12-25 it wasn't merged.

## Real libraries, same test

I ran three packages against a fake local server or their own test model, with a `break` after the first token (Starlette read to the end):

^ Anthropic SDK 2.25.0, Pydantic AI 2.84.0, Starlette 1.11.2
| What I called | Next span under | "Failed to detach" lines |
|---|---|---|
| Anthropic `messages.create(stream=True)`, sync and async | request | 0 |
| Anthropic `messages.stream()` inside my own async generator | request | 0 |
| Pydantic AI `run_stream_events()` and `run_stream()` | request | 0 |
| Pydantic AI `run_stream()` inside my own async generator | **the `chat` span of the run I dropped** | 0 |
| Same, with `aclosing` around my generator | request | 0 |
| Starlette `StreamingResponse` with a traced normal generator | request, but the span inside lost its parent | 1 |

The Anthropic SDK has spans built in, and makes its span current only while the request is sent, not while you read. Pydantic AI wants you to use `async with`, and then it cleans up properly.

The fourth row is my own fault, and probably the most common mistake here: a helper with `async with agent.run_stream(...)` that yields text to an endpoint. Break out of the helper and the `async with` hangs with it. Pydantic AI [puts the old context back with a plain `attach`](https://github.com/pydantic/pydantic-ai/pull/6572) instead of a detach, so there's no "Failed to detach" line. I did get a long traceback about a cancel scope closed in a different task. Same cause, different message.

## Find it in your code

1. Search for a `yield` inside `start_as_current_span`, `use_span`, or an `async with` of an agent library. `@contextmanager` functions are fine.
2. Search for `async for` with a `break`, a `return` or a timeout around it, and no `aclosing`.
3. In your traces, look for tool calls or whole requests sitting under an LLM stream span, and for stream spans that last much longer than the answer took.
4. Add a test: break out of your stream, open a span, assert its parent.

## Limits

- Made-up tokens, small generators, one process. The two main scripts gave identical output five times each on Python 3.11, 3.12 and 3.13, with OpenTelemetry API and SDK 1.45.3.
- The library run used API 1.46.2 with SDK 1.45.3, on 3.12. The context code in both API versions is the same.
- Garbage collection timing is up to Python. If it happens to run in the same task that started the stream, the detach can work and you get no log. The spans before it are still misfiled.
- CPython only. The clean results for a normal generator after a `break` or an exception depend on it closing objects right away.

Three files: [otel-stream-parents.py](/notes/otel-stream-parents.py) is the big table (`--spans` prints every span with its parent), [otel-next-request.py](/notes/otel-next-request.py) is the leak across requests, and [otel-stream-libraries.py](/notes/otel-stream-libraries.py) is the library test.

## Quick answers

### Is "Failed to detach context" safe to ignore?

Only if nothing else runs in the task that was reading the stream, or a span around the loop ends right after it. Otherwise check the parent of the next span. In my test the async log line came with a wrong parent in 7 of 10 cases.

### Why does it only show up with streaming?

It doesn't, but streaming is an easy way to get it. A generator can be paused with its span still current, and closed later by someone else. A normal function finishes in the context it started in. Moving a token between threads causes the same error.

### Does try/except around detach fix it?

No. It removes the log line. The span stays current in the task that read the stream, and my wrong-parent count stayed at 9 out of 22.

## Sources

- [Logfire docs: generators](https://pydantic.dev/docs/logfire/reference/generators/)
- [opentelemetry-python issue 2606: runtime context fails to detach token](https://github.com/open-telemetry/opentelemetry-python/issues/2606)
- [opentelemetry-python discussion 3792: span issues when merging async generators](https://github.com/open-telemetry/opentelemetry-python/discussions/3792)
- [opentelemetry-python pull request 6072: context scoping helpers](https://github.com/open-telemetry/opentelemetry-python/pull/6072)
- [Python docs: close asynchronous generators explicitly](https://docs.python.org/3/library/asyncio-dev.html#close-asynchronous-generators-explicitly)
- [Python docs: contextlib.aclosing](https://docs.python.org/3/library/contextlib.html#contextlib.aclosing)
- [PEP 525: asynchronous generators](https://peps.python.org/pep-0525/)
- [OpenInference issue 4826: Google ADK, the next run nests under the last](https://github.com/Arize-ai/openinference/issues/4826)
- [OpenInference issue 4874: Claude Agent SDK, same leak](https://github.com/Arize-ai/openinference/issues/4874)
- [Strands Agents issue 5331: nested generators left to the garbage collector](https://github.com/strands-agents/harness-sdk/issues/5331)
- [Pydantic AI pull request 6572: re-attach the old context instead of detaching](https://github.com/pydantic/pydantic-ai/pull/6572)
- [Langfuse Python SDK: propagation.py](https://github.com/langfuse/langfuse-python/blob/main/langfuse/_client/propagation.py)
- [OpenInference Agno instrumentation: _runs_wrapper.py](https://github.com/Arize-ai/openinference/blob/main/python/instrumentation/openinference-instrumentation-agno/src/openinference/instrumentation/agno/_runs_wrapper.py)
- [Starlette: concurrency.py](https://github.com/Kludex/starlette/blob/main/starlette/concurrency.py)
