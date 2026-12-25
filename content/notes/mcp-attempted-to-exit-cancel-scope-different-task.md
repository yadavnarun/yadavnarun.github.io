---
name: The MCP client that won't close
kind: Debugging
short: Why closing an MCP client raises "Attempted to exit cancel scope in a different task", why the same mistake sometimes hangs with no error, and a small class that fixes both.
metaTitle: MCP "exit cancel scope in a different task": the fix
metaDesc: 19 ways to open and close an MCP client, run over stdio and HTTP. Which ones error, which hang silently, why, and an owner-task class that fixes them all.
h1: MCP "Attempted to exit cancel scope in a different task": what causes it and what fixes it
published: 2026-12-26
updated: 2026-12-26
order: 62
group: Engineering
services: llm-application-development
related: mcp-tool-timeout, opentelemetry-failed-to-detach-context-llm-streaming, asyncio-event-loop-blocked, event-loop-is-closed-asyncopenai-asyncanthropic-second-call
---

You get this error when one asyncio task opens an MCP client and another task closes it. The fix is to open and close each client in the same task: `async with` around the code that uses it, the lifespan function in a web app, or one small task per client that opens it, waits, and closes it. Don't catch the error and move on. And over stdio, the same mistake can hang your program with no error at all.

## 19 ways to open and close a client

I ran each pattern against real local servers, over stdio and over HTTP on localhost. Every run was its own process with an 8 second limit, five runs per cell. All five always agreed. The clients are the usual `connect()` and `close()` pair: `stdio_client` or `streamable_http_client` plus `ClientSession` on an `AsyncExitStack`. The servers have one made-up echo tool.

^ mcp 2.4.1, anyio 4.16.0, Python 3.12, macOS. Five runs per cell
| What you do | stdio | HTTP |
|---|---|---|
| One task opens it and closes it | clean | clean |
| One task, two clients, newest closed first | clean | clean |
| Two clients on one shared `AsyncExitStack` | clean | clean |
| `gather` runs jobs, each opens and closes its own | clean | clean |
| Web app, opened and closed in the lifespan | clean | clean |
| `anyio.fail_after` around one tool call | clean | clean |
| `asyncio.wait_for` around connecting only | clean | clean |
| One task, two clients, oldest closed first | error | error |
| Opened in a task that has ended, closed in another | error | error |
| Opener busy with other work, closed by another task | error | error |
| `gather` opens two, main closes them | error | error |
| `gather` opens two, a second `gather` closes them | error | error |
| `break` out of an async generator that holds it | error | error |
| Fixture run the way pytest-asyncio does it | error | error |
| Web app, opened in the first request, closed at shutdown | error | error |
| Web app, opened in one request, closed in another | error | error |
| `anyio.fail_after` around connecting only | **hang** | error |
| Opener waits for the task that closes it | **hang** | error |
| Your code raises, nothing closes it | **hang** | error |

`mcp.Client`, entered with `__aenter__()` and left with `__aexit__()`, gave the same result in every cell, two runs each.

In all three hangs the server process was still running when time was up. I gave two of them a full minute and they were still stuck. After I killed the client, every server noticed and exited.

## The cause

An anyio cancel scope remembers which task entered it. On the way out it checks:

```python anyio 4.16.0, _backends/_asyncio.py, lines 471 to 483, shortened
if current_task() is not self._host_task:
    raise RuntimeError("Attempted to exit cancel scope in a different task than it was entered in")
...
if host_task_state is None or host_task_state.cancel_scope is not self:
    raise RuntimeError("Attempted to exit a cancel scope that isn't the current tasks's current cancel scope")
```

Every anyio task group contains such a scope. In the MCP SDK, `stdio_client`, `streamable_http_client` and `ClientSession` each keep a task group open for as long as you're connected. So you enter at least two scopes when you connect, and you must leave them in the same task, last one first. [anyio's docs](https://anyio.readthedocs.io/en/stable/cancellation.html) spell out that order and warn about exit stacks and generators.

That gives you two messages for two mistakes. "In a different task" means the wrong task. "Isn't the current tasks's current cancel scope" (the typo is theirs) means the right task in the wrong order.

Some of these don't look like two tasks:

- **`asyncio.gather`** wraps each coroutine in a task. The tasks that opened your clients are gone when it returns.
- **Web frameworks** handle each request in its own task here. The lifespan function is one task from start to end.
- **pytest-asyncio 1.5.0** [runs fixture setup and teardown](https://github.com/pytest-dev/pytest-asyncio/blob/v1.5.0/pytest_asyncio/plugin.py) as two `runner.run()` calls, so two tasks. I copied that sequence, pytest itself wasn't installed. anyio's own pytest plugin runs a fixture in one task since 3.6, says its docs.
- **`asyncio.wait_for`** is clean on 3.12, where it stays in your task. [Python 3.11's version](https://github.com/python/cpython/blob/3.11/Lib/asyncio/tasks.py) puts the coroutine in a new task, so I'd expect the error there. I only ran 3.12.

## Don't swallow the error

Catching the RuntimeError is a common workaround. Even openai-agents 0.30.0 has code that logs it at debug level and carries on. But the check runs before the scope cleans up after itself. `ClientSession` has already cancelled its scope by then, so anyio keeps cancelling whatever task entered it.

I looked at what was left after the error:

- **The task that opened the client got killed.** When it was busy with something else, it died with a `CancelledError`, 10 runs out of 10.
- **After closing the oldest of two clients first, the other one was dead too.** Its next call raised `Connection closed`. Then a plain `asyncio.sleep(0.1)` in that task raised `CancelledError`. That's one run per transport.

So in a long-lived process the damage shows up later, somewhere that has nothing to do with MCP.

## Why stdio hangs instead

### Nobody closed it

This is the nasty one. Your code raises while a client is open, and `asyncio.run()` never comes back. The traceback you need isn't printed either, because `asyncio.run()` only hands it over once it has finished shutting down.

It doesn't take a crash. When `main()` just returned with an `mcp.Client` still open, that hung too, 3 runs out of 3. The `connect()` pair hung the same way when a global still pointed at it. In a local variable, garbage collection got to it first and I saw the error instead.

```diagram asyncio.run() on the way out, with a stdio client still open
asyncio.run()     cancels all tasks, waits for them    <--- stuck
                          |
stdout reader     cancelled, but first reads until the server closes stdout
                          |
server            runs until its stdin is closed
                          |
stdin             closed by the generator's "finally"
                          |
asyncio.run()     closes generators in the NEXT step, never reached
```

I dumped the stacks to check. The main thread sits in `_cancel_all_tasks`, and the only task left is the reader in `_drain_stdout`. That wait is shielded from anyio's cancellation and has no time limit of its own. It uses no CPU, so it looks like an idle program.

`anyio.fail_after` around connecting only ends the same way. It leaves its scope while the client's scopes are still open, that raises the wrong-order error, nobody closes the client, and the hang hides the error.

A web app can do it as well: open a stdio client in a request, never close it, stop the server. uvicorn stopped serving and the process stayed (one run, 8 seconds). HTTP clients have no child process to wait for, so there you get the error and your traceback.

The code is the same on the SDK's main branch today. In 1.30.0 the reader has no such drain, so I'd expect the plain error there. I read that version and didn't run it.

### The opener waits for the closer

```python looks harmless, hangs over stdio
await client.connect()
await asyncio.create_task(client.close())
```

Closing cancels the session's scope, and that scope belongs to the opener. The opener is waiting for the closing task, so asyncio passes the cancel on to it. anyio repeats that on every pass of the loop: three seconds after the start it had done so about 184,000 times. The SDK does shield its shutdown, but only from anyio's own cancellation, and a comment in `stdio.py` says a native `task.cancel()` can still defeat it. Here it did. The step that closes the server's stdin never ran, so the server and the reader waited for each other again.

This one does burn CPU, about a quarter of a core on my laptop. Over HTTP you get the error, but the `DELETE` that ends the session never reached the server, 5 out of 5. The SDK's server keeps such a session for 30 minutes by default.

## The fix

**One block of code uses the client:** `async with`. When my code raised inside it, the server stopped and the traceback was there, on both transports.

**A web app:** open it in the lifespan function, before `yield`.

**Clients that come and go:** give each one a task that does nothing else. Other tasks may call the client, they just can't close it. They ask the owner to.

```python the core of mcp_owner_task.py
class OwnedClient:
    def __init__(self, make):
        self._make = make
        self._stop = asyncio.Event()
        self._task = None

    async def _own(self, ready):
        async with self._make() as client:      # enter and exit both happen in this task
            ready.set_result(client)
            await self._stop.wait()

    async def open(self):
        if self._task is not None:
            raise RuntimeError("already opened, make a new OwnedClient")
        ready = asyncio.get_running_loop().create_future()
        self._task = asyncio.create_task(self._own(ready), name="mcp-owner")
        try:
            await asyncio.wait({self._task, ready}, return_when=asyncio.FIRST_COMPLETED)
        except asyncio.CancelledError:          # your timeout fired while we were connecting
            self._task.cancel()
            await asyncio.wait({self._task})
            raise
        if self._task.done():
            self._task.result()                 # raises the real connection error
        return ready.result()

    async def close(self):
        if self._task is None:
            return
        self._stop.set()
        await asyncio.wait({self._task})        # wait() doesn't cancel the owner if we get cancelled
        if not self._task.cancelled():
            self._task.result()
```

```python using it, from any task, in any order
search = OwnedClient(lambda: Client("http://127.0.0.1:8000/mcp"))
session = await search.open()
await session.call_tool("echo", {"text": "hi"})
await search.close()
```

I put it under the same 19 patterns without changing them. **198 runs, 198 clean**, at least five per pattern on each transport. If you forget to close it, `asyncio.run()` cancels the owner, and the owner closes its client in the right task.

One hole is left: `close()` has to finish before your program ends. With a server that ignored its closed stdin, I gave `close()` half a second, let it time out and let the program exit. It hung, and the server was still running after I killed the client, 3 runs out of 3. After a timeout, call `close()` again and wait for it. The SDK kills a server like that after two seconds.

The [second script](/notes/mcp_owner_task_test.py) checks the edges: a missing command, nothing listening, a timeout while connecting, closing three times, a cancelled close, and a server that dies. One thing to know: if a call failed because the HTTP server went away, `close()` raises the reason. If no call ran in between, `close()` was clean.

The SDK docs have [their own version](https://py.sdk.modelcontextprotocol.io/troubleshooting/) since [11 December](https://github.com/modelcontextprotocol/python-sdk/pull/4049), built on an anyio task group. I ran a shortened copy oldest first and with a crash, and both were clean. Use it if you have a task group that lives as long as your clients. Mine is for when you don't, like opening a client in the first request that needs it.

## Libraries that manage clients for you

^ What happened with the helpers. Both transports gave the same result
| Helper | Result |
|---|---|
| langchain-mcp-adapters | Not installed here, not tested |
| mcp `ClientSessionGroup` | Clean |
| mcp `ClientSessionGroup`, dropping the older of two servers | Error, wrong order |
| mcp `ClientSessionGroup` with your own `exit_stack` | Error, different task |
| openai-agents 0.30.0, MCP servers used directly | Clean in all 19 patterns, two runs each |
| openai-agents 0.30.0, `MCPServerManager` | Clean |
| pydantic-ai 2.84.0, `MCPToolset` | Read only: it needs fastmcp, which I didn't have |

The openai-agents source explains its row: with mcp 2.x it starts one task per client that opens it, waits for an event and closes it. pydantic-ai has the same idea in a function called `_hold_client`. With an older version of either, check again.

## Where the issues stand

As of 25 December 2026:

- [#577](https://github.com/modelcontextprotocol/python-sdk/issues/577), closing out of order: open, marked P1. A pull request that would have allowed any order for stdio, [#3375](https://github.com/modelcontextprotocol/python-sdk/pull/3375), was closed by a bot after 12 seconds, because its author wasn't assigned to the issue. So that's no verdict on the idea.
- [#915](https://github.com/modelcontextprotocol/python-sdk/issues/915), `ClientSessionGroup` with an unreachable server: open, marked P1.
- [#4175](https://github.com/modelcontextprotocol/python-sdk/issues/4175), `ClientSessionGroup` with your own exit stack: open since 20 December.
- [#521](https://github.com/modelcontextprotocol/python-sdk/issues/521) and [#252](https://github.com/modelcontextprotocol/python-sdk/issues/252): closed.
- [pydantic-ai #2818](https://github.com/pydantic/pydantic-ai/issues/2818): closed on 7 May by [running the session in its own task](https://github.com/pydantic/pydantic-ai/pull/4514).

I found no issue about the exit hang. That's a few searches, so there may be one.

## Try yours

```bash with mcp 2.x installed and both files in one folder
python mcp-close-patterns.py fifo opener_done opener_waits crash
```

```text what it printed here
pattern             transport  what happened
fifo                stdio      1x error | says: wrong order
fifo                http       1x error | says: wrong order
opener_done         stdio      1x error | says: different task
opener_done         http       1x error | says: different task
opener_waits        stdio      1x hang | CPU busy | 1 servers still up
opener_waits        http       1x error | says: different task
crash               stdio      1x hang | CPU idle | 1 servers still up | MY TRACEBACK IS MISSING
crash               http       1x error | says: different task | my traceback shows
```

`--list` explains the names, `--api owned` runs the same patterns through the class. Downloads: [mcp-close-patterns.py](/notes/mcp-close-patterns.py), [mcp_owner_task.py](/notes/mcp_owner_task.py), and [all 590 runs as CSV](/notes/mcp-close-pattern-runs.csv).

## Limits

- One version of everything, one Mac, asyncio only. No trio, no Windows, no SSE transport.
- My servers exit as soon as their stdin closes. One that doesn't will take longer to close even when you do it right.
- The owner task copies context variables when you call `open()`. Over HTTP my calls still ran with the caller's current values, because the SDK passes them along. The `DELETE` at the end ran with the old ones.

## Sources

- [MCP Python SDK docs: troubleshooting](https://py.sdk.modelcontextprotocol.io/troubleshooting/)
- [MCP Python SDK 2.4.1: stdio.py](https://github.com/modelcontextprotocol/python-sdk/blob/v2.4.1/src/mcp/client/stdio.py)
- [MCP Python SDK 1.30.0: stdio client](https://github.com/modelcontextprotocol/python-sdk/blob/v1.30.0/src/mcp/client/stdio/__init__.py)
- [anyio docs: cancellation and timeouts](https://anyio.readthedocs.io/en/stable/cancellation.html)
- [anyio 4.16.0: asyncio backend](https://github.com/agronholm/anyio/blob/4.16.0/src/anyio/_backends/_asyncio.py)
- [CPython 3.12: asyncio.run and its shutdown](https://github.com/python/cpython/blob/3.12/Lib/asyncio/runners.py)
- [CPython 3.11: asyncio.wait_for](https://github.com/python/cpython/blob/3.11/Lib/asyncio/tasks.py)
- [pytest-asyncio 1.5.0: plugin.py](https://github.com/pytest-dev/pytest-asyncio/blob/v1.5.0/pytest_asyncio/plugin.py)
- [python-sdk issue 577](https://github.com/modelcontextprotocol/python-sdk/issues/577)
- [python-sdk pull request 4049](https://github.com/modelcontextprotocol/python-sdk/pull/4049)
- [pydantic-ai pull request 4514](https://github.com/pydantic/pydantic-ai/pull/4514)
