---
name: LangGraph retries, tested
kind: Experiment
short: Which errors LangGraph's RetryPolicy retries depends on your HTTP client. I ran 50 real errors through it and counted the double orders.
metaTitle: LangGraph RetryPolicy: What It Retries by Default, Tested
metaDesc: Real errors from requests, httpx, OpenAI and Anthropic run through LangGraph's default_retry_on, the double orders it causes, and a safe retry_on.
h1: What LangGraph's RetryPolicy retries by default, and when your tool runs twice
published: 2026-12-26
updated: 2026-12-26
order: 35
group: Engineering
services: llm-application-development, ai-automation
related: llm-sdk-default-timeouts-retries, mcp-tool-timeout, llm-stream-cut-off-no-error, agent-tool-approval-unlisted-tools-run, agent-tool-raises-exception-crash-or-message, ai-agent-infinite-loop-default-step-limits, event-loop-is-closed-asyncopenai-asyncanthropic-second-call, user-closes-chat-does-ai-agent-keep-running, ai-agent-refund-limit-what-api-keys-can-restrict, langgraph-deserializing-unregistered-type-blocked-becomes-dict
---

LangGraph's default `RetryPolicy()` retries every error it has no rule against, so the answer depends on your HTTP client. In 1.3.6 a read timeout is retried with `httpx` and not with `requests`. A 400 is retried with `requests` and not with `httpx`. And yes, it can run your tool twice: if the server commits and the reply gets lost, the retry places a second order. Nodes without a retry policy don't retry.

## The table

I made each client fail for real against a small server on my laptop, then passed the exception to `default_retry_on`. That's the function behind `RetryPolicy()`.

^ Does RetryPolicy() retry it? langgraph 1.3.6, 25 December 2026. SDKs = anthropic and openai, which gave the same answers.
| What happened | aiohttp | httpx | httpx2 | requests | urllib | SDKs |
|---|---|---|---|---|---|---|
| Status 400 | **yes** | no | **yes** | **yes** | no | **yes** |
| Status 429 | yes | no | yes | yes | no | yes |
| Status 503 | yes | yes | yes | yes | no | yes |
| No reply in time | no | yes | yes | no | no | yes |
| Connection dropped, no reply | yes | yes | yes | no | yes | yes |
| Connection refused | no | yes | yes | no | no | yes |

Versions: aiohttp 3.14.5, anthropic 2.25.0, httpx 0.29.0, httpx2 2.18.2, openai 3.76.1, requests 2.34.2, Python 3.12.

The rest, same test:

- **Retried:** a 401 from the OpenAI or Anthropic SDK, LangGraph's own `NodeTimeoutError`, a duplicate key in `sqlite3`, a `subprocess` command that exits with 1.
- **Not retried:** bad JSON, `KeyError`, `FileNotFoundError`, a timeout from `asyncio.wait_for`.

So a wrong API key gets three tries, and a plain Python timeout gets one.

[langgraph-retry-check.py](/notes/langgraph-retry-check.py) prints this table for the versions you have installed, and the order counts further down. One file, no API key, about 20 seconds.

## Why it comes out like this

[The function](https://github.com/langchain-ai/langgraph/blob/1.3.6/libs/langgraph/langgraph/_internal/_retry.py#L1-L29) is 29 lines. On 25 December the copy on `main` was identical to the 1.3.6 release. The checks run in this order:

```diagram default_retry_on, top to bottom
 built-in ConnectionError?      ──► retry
 httpx.HTTPStatusError?         ──► retry if 5xx
 requests.HTTPError?            ──► meant to be "retry if 5xx", always retries
 ValueError, RuntimeError,
 OSError and 9 more?            ──► don't retry
 anything else                  ──► retry
```

**The `requests` 400 is a bug.** Line 10 says `if exc.response else True`. In `requests`, a response with an error status counts as false, so the 5xx check never runs. It was reported in [issue 8802](https://github.com/langchain-ai/langgraph/issues/8802) on 2 September 2026, which is still open. A comment there has a smaller table for `requests` and `httpx`, and mine matches it. The [unit test](https://github.com/langchain-ai/langgraph/blob/1.3.6/libs/langgraph/tests/test_retry.py#L203-L208) for this case uses a `Mock()` as the response. A mock counts as true, so the test passes.

**The timeouts come down to family trees.** Every `requests` exception is an `OSError`, and `OSError` is on the deny list. `httpx` errors aren't, so they fall through to the last line. The same goes for the OpenAI and Anthropic SDKs, whatever the status code is.

**`httpx2` isn't `httpx`.** It's a separate package with its own classes, and both SDKs I tested depend on it now. The `httpx` check doesn't recognise its errors. Move a tool from one to the other and a 400 starts getting retried.

## What the docs say

The [fault tolerance page](https://docs.langchain.com/oss/python/langgraph/fault-tolerance), read on 25 December 2026, says that for libraries "such as `requests` and `httpx`, it only retries on 5xx status codes". My runs disagree in two places:

- `requests` errors with a 4xx status are retried too.
- `httpx` timeouts and dropped connections are retried, and those have no status code at all.

The page also lists `OSError` and its subclasses as not retried. The built-in `ConnectionError` is a subclass of `OSError`, and it's checked first, so it is retried.

The same page has a good section on idempotency, and it says clearly that a retry runs the whole node again. The part that's off is which errors get you there.

## When one order becomes two

Next, a made-up order server on 127.0.0.1. It saves the order first and misbehaves after that, but only on the first request. I wanted one order. This is what the server had at the end:

^ Orders on the server with RetryPolicy(). One wanted, the first attempt goes wrong.
| First attempt | aiohttp | httpx | httpx2 | requests | urllib |
|---|---|---|---|---|---|
| Order saved, reply lost | **2** | **2** | **2** | 1, error | **2** |
| Order saved, reply too slow | 1, error | **2** | **2** | 1, error | 1, error |
| Order saved, then a 503 | **2** | **2** | **2** | **2** | 1, error |
| Connection refused, nothing saved | 0, error | 1 | 1 | 0, error | 0, error |

Every 2 in there finished without an error. The graph says it went fine, and the customer has two orders. When every reply got lost, `httpx` made three, because `max_attempts` is 3 and includes the first try.

[Issue 9622](https://github.com/langchain-ai/langgraph/issues/9622) reported this for `httpx` on 7 November 2026 and has a short repro. It also suggests the rule I use below: retry only if the connection failed. It's open too. I saw no maintainer reply in either issue.

Look at the last row as well. A refused connection is the one failure here that's safe to retry, and three of the five clients give up on it.

## A retry_on you can copy

For a node that changes something, the useful question is "could the request have arrived?" Retry only if it couldn't:

```python for nodes that write
def retry_writes(exc):
    """For nodes that change something: True only if no connection was ever made.
    One write per node, no redirects (aiohttp, requests: allow_redirects=False), no POST retries in the client."""
    if isinstance(exc, (httpx.ConnectError, httpx.ConnectTimeout, httpx2.ConnectError,
                        httpx2.ConnectTimeout, requests.ConnectTimeout,
                        aiohttp.ClientConnectorError, ConnectionRefusedError)):
        return True
    if isinstance(exc, requests.ConnectionError):       # also covers lost replies, so look inside
        cause = exc.args[0] if exc.args else None
        return isinstance(getattr(cause, "reason", None), NewConnectionError)
    if isinstance(exc, urllib.error.URLError):
        return isinstance(exc.reason, (ConnectionRefusedError, socket.gaierror))
    return False

builder.add_node("order", place_order, retry_policy=RetryPolicy(retry_on=retry_writes))
```

`NewConnectionError` comes from `urllib3.exceptions`. Delete the clients you don't use.

In the same test it made one order for all five clients when the connection was refused, and never a second one in the other three rows. There you get the exception, and you should read it as "I don't know", not as "it failed".

Three ways to break it, all of which I tried:

- **Retrying every `requests.ConnectionError`.** That's part of a fix [proposed in issue 8802](https://github.com/langchain-ai/langgraph/issues/8802), and it's fine for reads. But `requests` uses that class for a refused connection and for a lost reply. With that rule, the lost reply gave me two orders.
- **Redirects.** `aiohttp`, `requests` and `urllib` follow them on a POST. My server saved the order and redirected to a dead host. That's a refused connection, so `retry_writes` said yes: two orders with each of the three. Pass `allow_redirects=False` to `aiohttp` and `requests`. `urllib` has no such option, it needs its own `HTTPRedirectHandler`. `httpx` and `httpx2` don't follow redirects unless you turn that on.
- **Retries inside the HTTP client.** I set up `urllib3`'s `Retry` to repeat POSTs. The first reply got lost, the second try was refused, and all my function saw was the refusal, so it said yes. That one was a separate quick check, it isn't in the script.

Reads and plain model calls can be generous. `retry_reads` in the script retries 408, 429, 5xx, timeouts and connection errors, and skips the other 4xx, for every client in the table. Set `max_retries=0` in the SDK if you use it. The OpenAI SDK has its own retries, and with `RetryPolicy()` on top, one node sent 9 requests on a 500.

## Then add an idempotency key

`retry_writes` lowers the odds. A key fixes the cause, if the server supports it: send the same key again and you get the first order back. The key has to be the same on every attempt:

```python a key that survives the retry
@tool
def place_order(sku: str, runtime: ToolRuntime) -> str:
    """Place an order."""
    thread = runtime.config["configurable"]["thread_id"]
    key = f"{thread}:{runtime.tool_call_id}"
    httpx.post(URL, json={"sku": sku}, headers={"Idempotency-Key": key}).raise_for_status()
    return "ordered"
```

`ToolRuntime` comes from `langgraph.prebuilt`. The key needs a `thread_id` in your config. With it, the lost reply left one order. With `uuid4()` inside the tool it left two, because each attempt makes a new key. The docs warn about that one as well.

If your state already has an order id, use that. A tool call id only covers retries of the same call. If the model sees an error and asks for the tool again, that's normally a new call with a new id.

Read how your provider handles repeats, too. [Stripe's v1 API](https://docs.stripe.com/api/idempotent_requests) saves the first result for a key and returns it again, "including `500` errors", and removes keys after at least 24 hours. So retrying a 500 there with the same key gets you the same 500.

## ToolNode and agents have their own traps

^ Same order server, one order wanted. langchain 1.7.1 for the agent row.
| Setup | Orders |
|---|---|
| Two tool calls in one `ToolNode`, the order worked, the other tool couldn't connect, `retry_writes` | **2** |
| Same, with one `Send` per tool call | 1 |
| `ToolNode(handle_tool_errors=True)`, reply lost, `RetryPolicy()` | 1 |
| `create_agent` with `ToolRetryMiddleware()`, `requests`, reply too slow | **2** |
| `add_node(..., timeout=0.3)`, async, reply too slow, `RetryPolicy()` | **2** |
| `asyncio.wait_for(..., 0.3)` inside the node instead | 1, error |

- **The first row is the nasty one.** The retry covers the node, and `ToolNode` runs [all calls in the message](https://github.com/langchain-ai/langgraph/blob/1.3.6/libs/prebuilt/langgraph/prebuilt/tool_node.py#L865) as one node. A finished order runs again because its neighbour failed (a comment on issue 9622 showed this first). A smarter `retry_on` doesn't help, since it only sees the neighbour's error. Send each call to its own task, which is what `create_agent` [does](https://github.com/langchain-ai/langchain/blob/langchain%3D%3D1.7.1/libs/langchain_v1/langchain/agents/factory.py), or use a key.
- **`handle_tool_errors=True` switches the policy off.** The error turns into a message for the model, so the node never fails. Now the model decides whether to try again.
- **`ToolRetryMiddleware` has different defaults.** Its function is also called [`default_retry_on`](https://github.com/langchain-ai/langchain/blob/langchain%3D%3D1.7.1/libs/langchain_v1/langchain/agents/middleware/_retry.py#L70-L76), but it retries nearly everything, including the `requests` timeout that LangGraph's version skips. You can pass it `retry_on=retry_writes`. In a separate check that left one order, and the timeout came out of `agent.invoke()` as an exception.
- **A node timeout is retried, your own timeout isn't.** Both mean the same thing to the order server.

## After a crash it's the same problem

Refusing to retry doesn't protect you from resuming. After `retry_writes` stopped at one order, I resumed the thread with `invoke(None, config)`, and the node ran again: two orders without a key, one with it. LangGraph treats that as expected. [Issue 9185](https://github.com/langchain-ai/langgraph/issues/9185) was closed with the advice to use an idempotency key, and the [docs](https://docs.langchain.com/oss/python/langgraph/fault-tolerance#retry-boundaries-and-idempotency) cover it well.

## What I didn't check

- One version of each package, on one Mac. A fix for issue 8802 would change the `requests` column, so run the script on your own versions.
- The server, orders and model replies are made up, and it all runs on localhost. No proxies, no TLS, no HTTP/2.
- I shortened the wait between attempts to keep the test fast. Everything else in the policy is the default.
- `retry_writes` says no when it isn't sure, for example with a proxy or TLS error in `requests`.

## Quick answers

### Does LangGraph retry nodes by default?

No. A node is retried only if you give it a `retry_policy`, or set one for the whole graph with `set_node_defaults`. With `RetryPolicy()` you get up to three attempts in total.

### Does RetryPolicy retry OpenAI and Anthropic errors?

Yes, all the ones I tried: 400, 401, 429, 503, timeouts and connection errors. The SDK's own retries run first, so the attempts multiply.

### Is LangGraph for JavaScript the same?

No. I only read [its source](https://github.com/langchain-ai/langgraphjs/blob/main/libs/langgraph-core/src/pregel/retry.ts) (`main`, 25 December 2026), I didn't run it. It skips a list of status codes (400 to 407 and 409), aborted requests and a few other cases, and retries the rest.

## Sources

- [LangGraph 1.3.6 source: default_retry_on](https://github.com/langchain-ai/langgraph/blob/1.3.6/libs/langgraph/langgraph/_internal/_retry.py)
- [LangGraph docs: fault tolerance](https://docs.langchain.com/oss/python/langgraph/fault-tolerance)
- [LangGraph issue 8802: requests errors are handled the wrong way round](https://github.com/langchain-ai/langgraph/issues/8802)
- [LangGraph issue 9622: a ToolNode runs again after the server committed](https://github.com/langchain-ai/langgraph/issues/9622)
- [LangGraph issue 9185: resuming repeats a side effect](https://github.com/langchain-ai/langgraph/issues/9185)
- [LangChain 1.7.1 source: retry defaults for middleware](https://github.com/langchain-ai/langchain/blob/langchain%3D%3D1.7.1/libs/langchain_v1/langchain/agents/middleware/_retry.py)
- [Stripe API: idempotent requests](https://docs.stripe.com/api/idempotent_requests)
