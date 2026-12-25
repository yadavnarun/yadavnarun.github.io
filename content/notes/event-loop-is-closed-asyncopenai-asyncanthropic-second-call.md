---
name: Event loop is closed, and the request was sent
kind: Debugging
short: One async LLM client, several asyncio.run calls, and a server that counts. OpenAI fails every second call, Anthropic quietly sends almost every call twice.
metaTitle: Event Loop Is Closed on Every 2nd LLM Call: Was It Sent?
metaDesc: AsyncOpenAI fails every second asyncio.run call, AsyncAnthropic sends it twice without an error. What the server received, per SDK, and four fixes tested.
h1: Event loop is closed on every second LLM call, but the request was usually sent
published: 2026-12-26
updated: 2026-12-26
order: 66
group: Engineering
services: llm-application-development
related: llm-sdk-default-timeouts-retries, asyncio-event-loop-blocked, langgraph-retry-policy-default-errors-tool-runs-twice
---

`asyncio.run()` closes its event loop, but your shared client keeps the connection it opened. The next run picks up that dead connection, writes your request to it, then crashes reading the answer. So the server usually got the request, and you lost the reply. In my test the OpenAI SDK raised the error on every second call. The Anthropic SDK hid it by retrying: 6 calls, no errors, 11 requests. Use one loop per process, or one client per run.

## What the server received

I put a dummy LLM server on localhost, shared one client across six `asyncio.run()` calls, and counted what arrived. Prompts are made up and short, retries are on their defaults. Six full runs gave the same counts.

^ Six asyncio.run calls on one shared client. Python 3.12 on macOS, versions from December 2026. Same counts over HTTP and TLS
| Library | Calls that failed | Requests received | What you see |
|---|---|---|---|
| anthropic 2.25.0 | 0 | **11** | Nothing. Calls 2 to 6 each take about half a second longer |
| google-genai 3.12.0 | 0 | 6 | Works |
| instructor 1.18.0 around AsyncOpenAI | 3 | 6 | `InstructorRetryException: Event loop is closed` |
| langchain-anthropic 1.9.3, one model object | 0 | **11** | Nothing, same as anthropic |
| langchain-openai 1.8.11, one model object | 3 | 6 | `RuntimeError: Event loop is closed` |
| litellm 1.115.0, `openai/` and `anthropic/` | 0 | 6 | Works |
| openai 3.76.1, normal and streaming | 3 | 6 | `RuntimeError: Event loop is closed` |
| openai-agents 0.30.0 | 3 | 6 | `RuntimeError: Event loop is closed` |
| pydantic-ai 2.84.0, client it made itself | 0 | 6 | Works |
| pydantic-ai 2.84.0, your own AsyncOpenAI | 3 | 6 | `RuntimeError: Event loop is closed` |

Every failed call in that table had reached the server in full. If you catch the error and run the job again, that's a second request too.

With retries off, only the two Anthropic rows change. They fail on calls 2, 4 and 6 with `Connection error.` (`APIConnectionError`, or `AnthropicConnectionError` in LangChain), and the event loop error sits underneath as the cause. That's easy to mistake for a network problem.

I can count requests. I can't see what a real provider does with a request whose client walked away, so I'm not claiming you pay twice. Neither SDK sent an idempotency key in my runs, so nothing in the request asks for the copy to be ignored. The retry does carry `x-stainless-retry-count: 1`.

## Why it's every second call

```diagram One client, two runs
 run 1   open connection ──► send ──► read ──► keep it for later
         loop 1 is closed. The connection still belongs to it
                                  │
 run 2   take it from the pool ◄──┘
         write()   goes straight to the socket     ──► server has the request
         read      asks loop 1 to watch the socket ──► "Event loop is closed"
         the broken connection leaves the pool
 run 3   pool is empty, new connection, works
```

I followed it through the installed source. The pool in httpcore2 (the OpenAI and Anthropic SDKs now sit on [httpx2](https://github.com/pydantic/httpx2)) hands out any idle connection to the same address. It never asks which loop opened it. asyncio's `write()` tries `sock.send()` right away, and that works without a loop. Reading needs the loop, and [`asyncio.run` closes its loop at the end](https://docs.python.org/3/library/asyncio-runner.html).

From there the SDKs differ in one line:

- **Anthropic** catches every `Exception` around the send, turns it into a connection error, and connection errors get retried.
- **OpenAI** only retries real transport errors. A `RuntimeError` goes straight to you. That's since [3.14.1](https://github.com/openai/openai-python/blob/main/CHANGELOG.md), from September 2026. In 3.14.0 the code still caught everything and retried, so an upgrade can turn a quiet double send into a loud error. I read that version, I didn't run it.

Google, LiteLLM and Pydantic AI handle it on purpose. Google keeps one pool per loop, LiteLLM puts the loop in its cache key, and Pydantic AI swaps its client when the loop has changed.

## When the request does not arrive

"The lost request was sent" isn't always true. Three things change it:

^ What happened to the calls that hit a dead connection
| Situation | Did the server get it? |
|---|---|
| Next run starts within 5 seconds, prompt up to 100 KB | Yes, 240 of 240 |
| Same, 500 KB | Mostly, 107 of 120 |
| Same, 2 MB | 33 of 120, the rest cut off halfway |
| Same, 8 MB | Almost never in full, 2 of 120 |
| 6 seconds between runs | No |
| Server had already hung up | No |

**The pause.** Both SDKs drop connections that were idle for more than 5 seconds. Dropping one also needs the dead loop, so you get the same error, but before anything is sent. OpenAI still fails every second call. Anthropic still loses half a second on the retry, without the double. So a busy worker sends doubles and a quiet one doesn't.

**The size.** `write()` pushes what fits in the socket buffer and leaves the rest to the loop, which is gone. My sizes are for localhost on a Mac, and they move around: in the last of six runs only 13 of 20 got through at 500 KB. A real network can have a different limit, so don't copy my numbers.

The error text is the same in all of these. The traceback isn't:

```python did it go out before it broke?
def was_sent(error):
    while error is not None:
        frame = error.__traceback__
        while frame is not None:
            if frame.tb_frame.f_code.co_name in ("_response_closed", "_receive_response_headers"):
                return True
            frame = frame.tb_next
        error = error.__cause__
    return False
```

It matched the server's log for all 1,397 failed calls in six full runs. "Sent" includes prompts that were cut off halfway. If the SDK retried first, it only judges the last try: with `max_retries=1` I got it to say no after the first try had reached the server. It reads private function names from httpcore2 2.18.2, so use it for debugging and don't build logic on it.

## More connections, more copies

If the first run makes five calls at once, five dead connections stay behind. The next single Anthropic call tried three of them, used up its two retries, and failed. One job, three requests received, over a second lost, and still an error. In total 9 calls became 15 requests.

## Where people run into it

I imitated these setups. Celery and pytest weren't installed.

^ Shared client, default retries. Failed calls and requests received
| Setup | OpenAI | Anthropic |
|---|---|---|
| Worker that calls asyncio.run per job, 6 jobs | 3 failed, 6 received | 0 failed, **11 received** |
| Tests with a new loop each, 6 tests | 3 failed, 6 received | 0 failed, **11 received** |
| Notebook, asyncio.run in a helper thread, 6 cells | 3 failed, 6 received | 0 failed, **11 received** |
| Notebook style, plain await on one loop, 6 cells | 0 failed, 6 received | 0 failed, 6 received |
| 4 threads, each job calls asyncio.run, 12 jobs | 4 to 6 failed, 12 received | 1 failed, **22 received** |
| 2 threads taking turns, both loops stay open, 6 jobs | 3 failed, 6 received | 0 failed, **11 received** |

In the last row no loop is closed, so the OpenAI error becomes `<asyncio.locks.Event object ...> is bound to a different event loop`. Same bug. Pydantic AI's own client fails there as well, 3 of 6, because it leaves the client alone while the other loop is running. With the 4 threads it failed between 0 and 4 of 12 times.

## Four fixes, same counter

All four gave 6 calls, 6 requests, 0 errors, on both SDKs. The price is in the connections:

^ Six calls after each fix
| Fix | Connections opened | What it costs |
|---|---|---|
| One loop for the process | 1 | You may have to restructure |
| One loop in a background thread, jobs handed over | 4, with 4 job threads | One extra thread to look after |
| A new client per run, closed inside it | 6 | A new connection and TLS handshake per run |
| Keep-alive off | 6 | A new connection for every call, also inside one run |

If your code is async all the way, call `asyncio.run(main())` once and stay inside. For sync code like a worker, I'd use the background loop:

```python one loop for all jobs in the process
loop = asyncio.new_event_loop()
threading.Thread(target=loop.run_forever, daemon=True).start()

def run(coroutine):                  # instead of asyncio.run
    return asyncio.run_coroutine_threadsafe(coroutine, loop).result()
```

Threads don't survive a fork. With Celery's prefork pool, start this in [`worker_process_init`](https://docs.celeryq.dev/en/stable/userguide/signals.html), not at import. That part I read and didn't run.

If you want to keep `asyncio.run` per job, make the client inside it:

```python a client that lives as long as its loop
async def job(prompt):
    async with AsyncOpenAI() as client:
        return await client.chat.completions.create(
            model=MODEL, messages=[{"role": "user", "content": prompt}])
```

And if you can't touch either, turn keep-alive off. `DefaultAsyncHttpxClient` exists in both SDKs:

```python no connection survives the call
client = AsyncAnthropic(http_client=DefaultAsyncHttpxClient(
    limits=httpx2.Limits(max_keepalive_connections=0)))
```

It also held with 40 jobs on 4 threads: 40 requests, no errors.

Some traps:

- **Closing the global client at the end of each run** breaks the next one. OpenAI raises `Cannot send a request, as the client has been closed.` Anthropic retries that for about a second and then reports a connection error.
- **openai-agents:** a new `OpenAIProvider` per run doesn't help, because providers share one HTTP client unless you pass your own. `OpenAIProvider(openai_client=client)` with a client per run worked, and so did one loop.
- **LangChain:** a new model object per run worked. That needs langchain-openai [1.8.2](https://github.com/langchain-ai/langchain/pull/41944) or newer. In 1.8.1 separate models still shared one hidden client. For langchain-anthropic, 1.7.0 still shared it and [1.8.0](https://github.com/langchain-ai/langchain/pull/41946) doesn't.
- **pytest-asyncio** gives [each test its own loop by default](https://pytest-asyncio.readthedocs.io/en/stable/reference/configuration.html). Make the client in a function-scoped fixture, or set `asyncio_default_test_loop_scope = session`.
- **Notebooks:** just `await` in the cell. The kernel already has [a loop that stays open](https://ipython.readthedocs.io/en/stable/interactive/autoawait.html).

## Check if you're sending doubles now

Turn on INFO logging for `anthropic._base_client` and look for `Retrying request to /v1/messages` on the first call of a run. Or use `with_raw_response` and read `retries_taken`: it was 0 on my first call and 1 on the second. If that happens on nearly every job while the provider looks healthy, it's probably this.

## What was known already

People have counted these doubles before me. I didn't find the size and pause results, or one table across libraries, in any of these threads.

^ The threads I checked on 25 December 2026
| Thread | State | What it adds |
|---|---|---|
| [openai-python 1059](https://github.com/openai/openai-python/issues/1059) | Closed, February 2024 | Closed with a pointer to httpcore 1.0.3. The pattern still fails on today's versions |
| [httpx discussion 2959](https://github.com/encode/httpx/discussions/2959) | Discussion | Names pooling as the cause, suggests `Connection: close` |
| [langchain 35783](https://github.com/langchain-ai/langchain/issues/35783) | Open | The hidden shared client, fixed for separate models in November |
| [local-deep-research 6293](https://github.com/LearningCircuit/local-deep-research/issues/6293) | Open | Counted 7 requests for 4 calls with the OpenAI SDK, in September, before 3.14.1 |
| [AutoGPT 15446](https://github.com/Significant-Gravitas/AutoGPT/pull/15446) | Merged, November 2026 | One AsyncOpenAI shared by two open loops, retried by the SDK: 46 of 47 calls arrived twice |
| [Strands 6176](https://github.com/strands-agents/harness-sdk/pull/6176) | Open pull request | The Anthropic double: 3 requests for 2 calls |
| [openai-agents 6440](https://github.com/openai/openai-agents-python/issues/6440) | Closed as not planned, December 2026 | The failed runs had been answered. The default stays shared, and the [docs](https://github.com/openai/openai-agents-python/blob/main/docs/running_agents.md#event-loop-errors-in-repeated-runs) now show a client per loop |
| [agno 12493](https://github.com/agno-agi/agno/issues/12493) | Open | Same bug, and the agent returns the error text as its answer |

## Limits

One Mac, Python 3.12, HTTP/1.1, asyncio's own loop. I didn't run Linux, Windows, uvloop, HTTP/2 or a real API. For Google's SDK I tested the aiohttp and httpx2 backends, with its optional retries on and off.

[event-loop-closed-counter.py](/notes/event-loop-closed-counter.py) has the server and every test above. It takes three to four minutes, skips libraries you don't have, and `python event-loop-closed-counter.py sdks` runs just the first table, with retries on and then off.

## Quick answers

### Does nest_asyncio fix "Event loop is closed"?

It's suggested in the httpx thread, but I didn't test it. It's made for running a loop inside a running loop, which is a different problem. A client per run or one loop fixes the cause.

### Is it safe to just retry the failed call?

The retry works, because the broken connection is gone, unless several dead ones are waiting. The provider may see the same prompt twice. Your tools don't run twice from this, since only one answer reaches your code.

## Sources

- [openai-python changelog, 3.14.1](https://github.com/openai/openai-python/blob/main/CHANGELOG.md)
- [openai-python issue 1059](https://github.com/openai/openai-python/issues/1059)
- [httpx discussion 2959](https://github.com/encode/httpx/discussions/2959)
- [httpx2 source](https://github.com/pydantic/httpx2)
- [LangChain pull request 41944](https://github.com/langchain-ai/langchain/pull/41944)
- [LangChain pull request 41946](https://github.com/langchain-ai/langchain/pull/41946)
- [LangChain issue 35783](https://github.com/langchain-ai/langchain/issues/35783)
- [local-deep-research issue 6293](https://github.com/LearningCircuit/local-deep-research/issues/6293)
- [agno issue 12493](https://github.com/agno-agi/agno/issues/12493)
- [AutoGPT pull request 15446](https://github.com/Significant-Gravitas/AutoGPT/pull/15446)
- [Strands pull request 6176](https://github.com/strands-agents/harness-sdk/pull/6176)
- [openai-agents issue 6440](https://github.com/openai/openai-agents-python/issues/6440)
- [openai-agents docs: event loop errors in repeated runs](https://github.com/openai/openai-agents-python/blob/main/docs/running_agents.md#event-loop-errors-in-repeated-runs)
- [Pydantic AI: troubleshooting](https://pydantic.dev/docs/ai/overview/troubleshooting/)
- [Python docs: asyncio runners](https://docs.python.org/3/library/asyncio-runner.html)
- [pytest-asyncio: configuration](https://pytest-asyncio.readthedocs.io/en/stable/reference/configuration.html)
- [Celery docs: signals](https://docs.celeryq.dev/en/stable/userguide/signals.html)
- [IPython docs: autoawait](https://ipython.readthedocs.io/en/stable/interactive/autoawait.html)
