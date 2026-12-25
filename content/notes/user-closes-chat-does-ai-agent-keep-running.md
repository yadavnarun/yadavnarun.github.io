---
name: The user closed the chat
kind: Experiment
short: I hung up on 13 kinds of endpoint and three agent SDKs in the middle of a refund. Some finished with nobody watching. Some paid the money and never wrote it down.
metaTitle: User Closes the Chat: Does the AI Agent Keep Running?
metaDesc: It depends on the endpoint. I hung up on Starlette, Node, LangGraph, OpenAI Agents and Pydantic AI in the middle of a refund. Results and a fix.
h1: If a user closes the chat, does the AI agent keep running?
published: 2026-12-26
updated: 2026-12-26
order: 69
group: Engineering
services: llm-application-development, ai-automation
related: llm-stream-cut-off-no-error, agent-tool-approval-unlisted-tools-run, langgraph-retry-policy-default-errors-tool-runs-twice, ai-agent-refund-limit-what-api-keys-can-restrict, bot-still-replies-after-human-takes-over-chat, langgraph-deserializing-unregistered-type-blocked-becomes-dict
---

It depends on how your server sends the answer. In my tests an async stream in Starlette stopped at once, even halfway through a refund. A JSON endpoint, a background task and a plain Node `res.write` loop all ran to the end with nobody watching. So decide it yourself: run the agent apart from the connection, let tools that write finish, and choose whether leaving means stop or carry on.

## What each endpoint does

I ran real servers on my laptop with a fake LLM behind them. A client opens the chat and closes the socket in the middle of three jobs:

- **Steps:** 10 small steps. The client leaves during step 3, so 7 are left.
- **Refund:** a tool that writes "paid", waits 0.4 seconds, then writes "recorded". The client leaves in between.
- **LLM:** an answer of 40 words, one every 50 ms. The client leaves after 5.

^ 5 runs per cell. Starlette 1.11.2 on uvicorn 0.58.0, Node 24.15.0. The refund is made up.
| Endpoint | Steps after leaving | Refund | LLM call |
|---|---|---|---|
| Starlette, async stream | 0 of 7 | **half done** | cut at 5 |
| Starlette, async stream behind HTTP middleware | 0 of 7 | **half done** | cut at 5 |
| Starlette, sync stream | 0 of 7 | done, then stopped | ran to 40 |
| Starlette, WebSocket that sends every step | 0 of 7 | done, then stopped | cut at 6 |
| Starlette, WebSocket that sends once at the end | 7 of 7 | done, went on | ran to 40 |
| Starlette, JSON endpoint, `async def` or `def` | 7 of 7 | done, went on | ran to 40 |
| Starlette, `BackgroundTask` after a JSON reply | 7 of 7 | done, went on | ran to 40 |
| Starlette, own task feeding a queue | 7 of 7 | done, went on | ran to 40 |
| Node, `res.write` in a loop | 7 of 7 | done, went on | ran to 40 |
| Node, JSON endpoint | 7 of 7 | done, went on | ran to 40 |
| Node, `stream.pipeline` | 0 of 7 | done, then stopped | cut at 6 |
| Node, `AbortSignal` on `close` | 0 of 7 | done, then stopped | cut at 5 |

"Half done" is the bad one. The money is gone and your database doesn't know.

FastAPI [hands you Starlette's](https://github.com/fastapi/fastapi/blob/master/fastapi/responses.py) `StreamingResponse`, but I didn't have FastAPI installed, so I ran Starlette only.

You can run it on your own versions: [user-leaves-test.py](/notes/user-leaves-test.py) takes about 40 seconds, [user-leaves-test.mjs](/notes/user-leaves-test.mjs) about 10. No API key.

## Why they differ

**Async stream.** Starlette runs two things side by side: your generator, and a listener that waits for the disconnect. When the listener fires, it [cancels the generator](https://github.com/Kludex/starlette/blob/1.11.2/starlette/responses.py#L272-L287). In asyncio a cancel lands on whatever `await` you're sitting in. If that's the gap between two writes, that's where your tool ends.

**JSON endpoint.** Nobody is listening. The handler works through the whole job and sends the answer to a closed socket.

**Sync stream.** The generator runs in a thread, and [the cancel waits for that thread](https://github.com/agronholm/anyio/blob/4.16.0/src/anyio/_backends/_asyncio.py#L2744). So the current step finishes and the next one never starts. The LLM connection is the surprise. The abandoned generator isn't closed right away. In my trace the cancel's own traceback kept it alive until Python's garbage collector ran, so its `finally` ran late and the LLM kept sending.

**WebSocket.** It finds out when it tries to send. An agent that stays silent for a minute works for a minute.

**Node.** A `for await` loop with `res.write` doesn't care whether the reader is still there. `stream.pipeline` closes the generator, but only at the next `yield`.

This can change with the web server too. If a server announces ASGI spec 2.4 or newer, Starlette skips the listener and only notices when a send fails. uvicorn 0.58.0 announces 2.3. Hypercorn 0.18.0 says 2.1, but its [main branch says 2.4](https://github.com/pgjones/hypercorn/blob/main/src/hypercorn/protocol/http_stream.py). I read that part and didn't run it.

Two more cases I ran:

- **The client goes silent without hanging up.** The async stream ran all 7 steps. This stands in for a phone that lost its signal. The server can't react to a goodbye it never got.
- **`StreamingResponse(..., background=task)`.** The stream was cut and the background task still ran, 5 out of 5. If that task saves the answer, it saves half of one.

## LangGraph, OpenAI Agents and Pydantic AI

Same refund, now as a tool inside a real agent loop, streamed through the async pattern.

^ User leaves in the middle of one tool call. 5 runs per cell. langgraph 1.3.6, langchain 1.7.1, openai-agents 0.30.0, pydantic-ai-slim 2.84.0
| Agent | `async def` refund | `def` refund | LLM writing the answer |
|---|---|---|---|
| LangGraph, `stream_mode="messages"` | done | done | **ran to 40 of 40** |
| LangGraph, `stream_mode="updates"` | **half done** | done | cut at 5 or 6 |
| OpenAI Agents, `stream_events()` | **half done** | done | cut at 5 |
| Pydantic AI, `run_stream_events()` | **half done** | done | cut at 5 |

In every row the loop was dead afterwards. The LLM never heard that the refund had worked.

A plain `def` tool runs in a thread, and Python has no safe way to stop a thread, so it finishes. Switch the same tool to `async def` and it can be cut in half.

**The odd row is LangGraph with `messages`.** Only the stream mode changed, and now the tool and the LLM call keep going. I traced it. On exit, LangGraph starts [a cleanup task](https://github.com/langchain-ai/langgraph/blob/1.3.6/libs/langgraph/langgraph/pregel/_loop.py#L2263-L2267) that is supposed to cancel the running nodes. Starlette's cancel comes from AnyIO, which [repeats it](https://github.com/agronholm/anyio/blob/4.16.0/src/anyio/_backends/_asyncio.py#L640-L645) until everything has stopped. The second cancel hits the cleanup task before it has started, so nobody cancels the nodes. In `updates` mode a single node runs inside the same task, so the first cancel reaches it.

That only holds for one tool call at a time. When the LLM asked for two refunds at once, LangGraph gave each its own task, and `updates` behaved like `messages`: both refunds finished, 5 out of 5. OpenAI Agents and Pydantic AI still got cut.

I'm not the first to find that. [Issue 5682](https://github.com/langchain-ai/langgraph/issues/5682) reports it for subgraphs and is still open. [Pull request 6775](https://github.com/langchain-ai/langgraph/pull/6775) names the same cause and was closed without a merge. My run shows that you don't need a subgraph for it. The code on `main` was the same on 25 December.

## Resuming can pay twice

With a checkpointer, LangGraph had saved the tool call and no result, and `tools` was still the next step. I resumed the thread with `astream(None, config)`:

^ Cut inside the refund with a plain `task.cancel()`, then resumed. Same result in 3 runs of the script
| Refund tool | "paid" | "recorded" |
|---|---|---|
| Plain `async def` | **2 times** | 1 time |
| Protected from the cut | **2 times** | 2 times |
| Protected, and checks if this order is already paid | 1 time | 1 time |

I also hung up on a real Starlette stream and resumed that. Without the check, it paid twice every time, in `messages` and in `updates` mode.

Protecting the tool isn't enough, because the graph never saw that it finished. The tool needs its own memory: an idempotency key at the payment provider, or a lookup by order ID before it pays. Retries cause [the same double run](/notes/langgraph-retry-policy-default-errors-tool-runs-twice). If you add a new message instead of resuming, watch out for [a tool call without a result](/notes/trim-chat-history-tool-use-without-tool-result).

## The fix: separate the run from the connection

[agent_runs.py](/notes/agent_runs.py) is about 115 lines. The agent runs in its own task and writes into a list. The HTTP response only reads that list.

```python Both wishes, one switch
RUNS = Runs()

@finish_once_started              # a stop waits for this tool
async def refund(order_id): ...

async def chat(request):
    RUNS.start(run_id, my_agent(...))
    return RunResponse(RUNS, run_id, on_leave="finish")   # or "stop"

async def come_back(request):     # the user opens the chat again
    return RunResponse(RUNS, run_id)

async def stop_button(request):
    RUNS.stop(run_id)
```

I ran the same cases against it:

^ 5 runs per cell. The last two columns are the same for all four agent setups above
| Setting | Steps after leaving | Refund | LLM call | Agents: refund | Agents: LLM asked again |
|---|---|---|---|---|---|
| `on_leave="stop"` | 0 of 7 | done, then stopped | cut at 5 | done | no |
| `on_leave="finish"` | 7 of 7 | done, went on | ran to 40 | done | yes |

When I came back to the finished run, it replayed everything: refunding, refunded, emailed. The stopped run showed "refunding" and nothing else, although the refund did go through. So after a stop, read the real state from your database before you tell the user anything.

It also fixes the LangGraph row, because the run gets one normal cancel and the cleanup has time to work.

What it doesn't do:

- It lives in the memory of one process. A deploy kills the run, and a second worker can't see it. If the action matters, put the run in a job queue and the events in a database.
- `finish_once_started` protects against a cancel. A crash between "paid" and "recorded" still leaves you with half.
- If the agent crashes, the answer just ends, and the user can't tell it from a finished one. The error is in your log and `RUNS.status(run_id)` says "failed", so check that and show it.
- After a restart the old run ID raises a `KeyError`. Catch it and send a 404.
- It doesn't check who is asking. Make sure the run belongs to the user before you show it or stop it.

## Stop or finish?

To your server, a train going into a tunnel can look the same as a user who changed their mind. So I don't guess what they meant. I go by what the agent is doing:

- **Only reading or writing text:** stop when they leave.
- **Already changing something:** finish that action, save the result, show it when they come back.
- **Waiting for a yes from the user:** save the question and wait. A closed chat is not a yes. Which tools should ask at all is [another note](/notes/agent-tool-approval-unlisted-tools-run).

In Node, pass the abort signal to the LLM call and check it between tools. Don't pass it into the middle of a write.

## Proxies and hosts, from their docs

I read these on 25 December 2026 and ran none of them.

^ What the official docs say about a client that leaves
| Where | What's written |
|---|---|
| AWS Lambda, response streaming | Streams "are not interrupted or stopped when the invoking client connection is broken" |
| Cloudflare Workers | `ctx.waitUntil()` can extend work "for up to 30 seconds after the response is sent or the client disconnects" |
| LangGraph Agent Server | `stream.disconnect()` leaves the agent running, `stream.stop()` cancels the run by default |
| nginx | `proxy_ignore_client_abort` is off by default. It decides if the connection to your app is closed when the client leaves |
| OpenAI Responses API | To cancel a normal response, "close the connection". In background mode it continues and you can reconnect |
| Vercel Functions | Cancellation "is opt-in and available only in the Node.js runtime" |

So your laptop test isn't the whole answer. Close the tab once on the real deployment, in the middle of a slow tool, and read the log.

The other direction, where the LLM's stream dies and your user is still there, is in [this note](/notes/llm-stream-cut-off-no-error).

## Limits

Everything ran on one Mac with Python 3.12.13, over plain HTTP/1.1, with a fake LLM and a made-up refund. The client was a script that closes a socket, which stands in for a closed tab. I tested no browser, no HTTP/2 and no proxy. The timing of "cut at 5" would look different with a real provider. [The agent test](/notes/user-leaves-agents-test.py) needs `agent_runs.py` next to it.

## Quick answers

### Does closing the browser tab stop the LLM from generating?

Only if your server closes its own connection to the LLM. In my tests an async Starlette stream did that within one word. A JSON endpoint, a plain Node loop and LangGraph with `stream_mode="messages"` let it write to the end.

### Can a tool call really be cut in half?

Yes. An `async def` tool in a Starlette stream stopped between its two writes in 5 of 5 runs, with OpenAI Agents, Pydantic AI and LangGraph in `updates` mode with one tool call at a time. A plain `def` tool always finished.

### Should I poll `request.is_disconnected()`?

Not in a `StreamingResponse` on uvicorn, because Starlette already cancels the stream for you. In a JSON endpoint it works: when I asked before every step, the job stopped after the current one, 5 out of 5. You only notice at the moments you ask, so a slow tool still runs to its end.

## Sources

- [Starlette 1.11.2, StreamingResponse](https://github.com/Kludex/starlette/blob/1.11.2/starlette/responses.py#L272-L287)
- [AnyIO 4.16.0, asyncio backend](https://github.com/agronholm/anyio/blob/4.16.0/src/anyio/_backends/_asyncio.py)
- [ASGI spec, HTTP and WebSocket](https://github.com/django/asgiref/blob/main/specs/www.rst)
- [FastAPI, responses.py](https://github.com/fastapi/fastapi/blob/master/fastapi/responses.py)
- [Hypercorn main, HTTP stream](https://github.com/pgjones/hypercorn/blob/main/src/hypercorn/protocol/http_stream.py)
- [LangGraph 1.3.6, AsyncPregelLoop](https://github.com/langchain-ai/langgraph/blob/1.3.6/libs/langgraph/langgraph/pregel/_loop.py#L2263-L2267)
- [LangGraph issue 5682](https://github.com/langchain-ai/langgraph/issues/5682)
- [LangGraph pull request 6775](https://github.com/langchain-ai/langgraph/pull/6775)
- [LangChain docs, join and rejoin](https://docs.langchain.com/oss/python/langchain/frontend/join-rejoin)
- [AWS Lambda, response streaming](https://docs.aws.amazon.com/lambda/latest/dg/configuration-response-streaming.html)
- [Cloudflare Workers, context](https://developers.cloudflare.com/workers/runtime-apis/context/)
- [nginx, proxy_ignore_client_abort](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_ignore_client_abort)
- [OpenAI, background mode](https://developers.openai.com/api/docs/guides/background)
- [Vercel Functions API reference](https://vercel.com/docs/functions/functions-api-reference)
