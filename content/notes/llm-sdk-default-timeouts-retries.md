---
name: LLM SDK timeouts and retries
kind: Experiment
short: What each LLM SDK really does when the API hangs or fails. Some wait 30 minutes, some wait forever, and a ping every second gets past most of them.
metaTitle: LLM SDK Default Timeouts and Retries, Measured
metaDesc: Default timeout, retries, requests sent and worst-case wait for the OpenAI, Anthropic, Gemini, LangChain and LiteLLM SDKs, against a fake server.
h1: Your LLM call can hang for 30 minutes, or forever, on default settings
published: 2026-12-26
updated: 2026-12-26
order: 15
group: Engineering
services: llm-application-development, architecture-review, voice-ai-agents
related: llm-stream-cut-off-no-error, llm-failover-lost-tool-calls, mcp-tool-timeout, asyncio-event-loop-blocked, langgraph-retry-policy-default-errors-tool-runs-twice, event-loop-is-closed-asyncopenai-asyncanthropic-second-call, claude-reply-cut-off-default-max-tokens-by-framework, ai-agent-stopped-credits-ran-out-zero-balance
---

The OpenAI and Anthropic Python SDKs default to a 600 second read timeout and 2 retries, so a server that never answers holds your call for about 30 minutes. LangChain's wrappers for both switch that timeout off, and Google's `google-genai` never sets one, so those can wait forever. And that 600 seconds only limits the silence between bytes. A server that keeps sending pings never triggers it.

## The table

I pointed each SDK at a fake server on my laptop, on 24 December 2026. The timeouts are what reached the HTTP library with nothing configured. The requests are what the server counted for one call that kept getting a 500. The last column is arithmetic, because I wasn't going to sit there for 70 minutes.

^ Python SDK defaults, one call. Worst case = the server accepts the request and never sends a byte.
| SDK | Version | Connect / read timeout | Requests sent on a 500 | Worst-case wait |
|---|---|---|---|---|
| `anthropic` | 2.25.0 | 5 s / 600 s | 3 | 30 min |
| `google-genai` | 3.12.0 | none / none | 1 | no limit |
| `google-genai` with empty `HttpRetryOptions()` | 3.12.0 | none / none | 5 | no limit |
| `google-genai`, `interactions.create` | 3.12.0 | none / none | 5 | no limit |
| `instructor` on OpenAI | 1.18.0 | 5 s / 600 s | 3 | 30 min |
| `langchain-anthropic` | 1.9.3 | **none / none** | 3 | no limit |
| `langchain-openai` | 1.8.11 | **none / none** | 3 | no limit |
| `langchain-openai` with `.with_retry()` | 1.8.11 | **none / none** | 9 | no limit |
| `litellm` | 1.115.0 | 600 s / 600 s | 3 | 30 min |
| `litellm` with `num_retries=3` | 1.115.0 | 600 s / 600 s | **7** | 70 min |
| `openai` | 3.76.1 | 5 s / 600 s | 3 | 30 min |
| `openai-agents` | 0.30.0 | 5 s / 600 s | 3 | 30 min |
| `pydantic-ai-slim` on OpenAI | 2.84.0 | 5 s / 600 s | 3 | 30 min |

"No limit" means the client has none. A proxy or the provider may well hang up first, but that's their decision.

I checked the arithmetic with `timeout=2` against a server that hangs. The rows with three attempts gave up after 7 to 7.5 seconds: three times 2, plus two short pauses. LiteLLM with `num_retries=3` took 17 seconds, and LangChain with `.with_retry()` took 26.

The script is [llm-sdk-timeouts.py](/notes/llm-sdk-timeouts.py). One file, no API key, about 45 seconds. Defaults move between releases, so run it on your own versions before you quote my table.

## Three rows that surprised me

**LangChain passes `None`, and `None` means off.** One [guide](https://markaicode.com/errors/langchain-openai-timeout-fix/) says `request_timeout=None` lets the SDK's 600 seconds apply. A [forum answer](https://forum.langchain.com/t/agent-stalling-and-llm-response-not-returning-anything/3125) says there's no timeout at all. The forum is right for the version I ran. The OpenAI SDK only uses its default when you leave the argument out, and [`ChatOpenAI` always passes it](https://github.com/langchain-ai/langchain/blob/langchain-openai%3D%3D1.8.11/libs/partners/openai/langchain_openai/chat_models/base.py). Async streaming is the exception. There both wrappers get 120 seconds to open the stream, retries included, and 120 more for each chunk. Pings don't reset that limit in `langchain-openai`. In `langchain-anthropic` they do.

**Google's docs say it retries. My client didn't.** The [retry page](https://docs.cloud.google.com/vertex-ai/generative-ai/docs/retry-strategy?hl=en) (updated 23 December 2026) says the Python SDK retries "up to four times" and handles this by default. I got one request on a 500, with a normal client and with `vertexai=True`. The [source](https://github.com/googleapis/python-genai/blob/v3.12.0/google/genai/_api_client.py) agrees with my server: without retry options it uses a "never retry" strategy. Pass an empty `HttpRetryOptions()` and you get the documented five attempts.

**LiteLLM's `num_retries=3` sends 7 requests.** The number is used twice. First it goes to the OpenAI client as `max_retries`, which makes 4 requests. When those fail, LiteLLM's own retry loop makes 3 more. `max_retries=3` sent 4. That second loop needs the `tenacity` package on sync calls, and LiteLLM doesn't install it for you. When I hid it, `num_retries=3` sent 4 too. You may also find a 6000 second timeout in [LiteLLM's constants](https://github.com/BerriAI/litellm/blob/v1.115.0/litellm/constants.py). A comment there says chat `completion()` maps it down to 600, and that's what reached the HTTP library.

## A read timeout isn't a deadline

This is the part that bites. `timeout=20` looks like "give up after 20 seconds". In the Python SDKs it goes to the HTTP library (now `httpx2`, which carries on from HTTPX), where the [read timeout](https://www.python-httpx.org/advanced/timeouts/) is the longest wait for *a chunk of data*. Every chunk starts a new wait.

```diagram timeout=2, one ping per second
 seconds   0    1    2    3    4    5    6    7    8
 server    ping ping ping ping ping ping ping ping end
 silence   └─1s─┴─1s─┴─1s─┴─1s─┴─1s─┴─1s─┴─1s─┴─1s─┘
 read timeout of 2 s: never reached
```

^ Everything set to 2 seconds. The server keeps sending something for 8.
| Call | What the server sends | Ended after | Result |
|---|---|---|---|
| `anthropic`, stream | a ping every second | 8.1 s | no error |
| `anthropic`, stream | one ping, then silence | 2.0 s | timeout |
| `openai`, stream | a keep-alive comment every second | 8.1 s | no error |
| `openai`, stream | one comment, then silence | 2.0 s | timeout |
| `openai`, no stream | a space every second, then the JSON | 8.1 s | no error |
| `google-genai`, sync | a space every second, then the JSON | 8.1 s | no error |
| `google-genai`, async with `aiohttp` | a space every second, then the JSON | **2.0 s** | timeout |
| `langchain-openai`, `astream` with `stream_chunk_timeout=2` | a keep-alive comment every second | **2.0 s** | timeout |
| `openai`, async inside `asyncio.wait_for(..., 2)` | a keep-alive comment every second | **2.0 s** | timeout |

Pings are a real thing. Anthropic [documents](https://platform.claude.com/docs/en/build-with-claude/streaming#ping-events) that a stream may include any number of them.

Your own loop won't notice either. Both SDKs swallow the pings, so `for chunk in stream` just sits there. During nine pings my loop got zero events from OpenAI's SDK, and from Anthropic's only the final one. Checking the clock inside the loop doesn't help if the loop never turns.

Two more details:

- **Google's timeout changes meaning.** In the sync client it's the gap between bytes. In the async client with `aiohttp` installed it's the total. It's also in milliseconds.
- **Anthropic's streams have a second limit.** Once a stream has started, [5 minutes without data](https://platform.claude.com/docs/en/cli-sdks-libraries/sdks/python#timeouts) ends it, unless you set your own timeout. A ping counts as data.

### Node is different again

I ran the OpenAI JavaScript SDK too, version 6.49.0 on Node 24. That's an old one, from July 2026. It's what I had on disk, and the current release is 7.82.1. Same defaults, 600 seconds and 2 retries, and 3 requests on a 500. But its timer [stops as soon as the headers arrive](https://github.com/openai/openai-node/blob/v6.49.0/src/client.ts). With `timeout: 2000` and a server that sent headers and then went silent for 8 seconds, the call waited the full 8 and returned happily. That was true with and without streaming.

Newer versions fix half of it. I read the [7.82.1 source](https://github.com/openai/openai-node/blob/v7.82.1/src/client.ts) and didn't run it: without streaming, the timeout now covers reading the body too, and running out triggers a retry. The code first shows up in 7.5.0. Streams are skipped, so there the timer still ends at the headers.

For a stream you're left with whatever `fetch` does after the headers. In Node that's undici, which [documents](https://github.com/nodejs/undici/blob/v7.24.4/docs/docs/api/Client.md) 300 seconds, both for the headers and for silence in the body. So a server that never answers should fail after 5 minutes per attempt, before the SDK's 10. The 7.82.1 source warns about that too. I read both and didn't wait for it. The test is [llm-sdk-timeouts-node.mjs](/notes/llm-sdk-timeouts-node.mjs).

## Retry-After can be longer than all of it

A 429 can come with a `Retry-After` header, and the SDKs don't agree on how much to trust it. I sent `Retry-After: 3600` and recorded the sleeps without sleeping them.

^ A 429 that asks for one hour
| SDK | Requests | Sleeps it asked for |
|---|---|---|
| `anthropic` | 3 | 1 hour, 1 hour |
| `google-genai`, `interactions.create` | 5 | 1 hour, four times |
| `openai` | 1 | none, it raises straight away |

OpenAI's SDK [stops at 120 seconds](https://github.com/openai/openai-python/blob/v3.76.1/src/openai/_constants.py): it slept for 119 and refused 121. Anthropic's docs say the SDK [waits as long as the header says](https://platform.claude.com/docs/en/api/errors#retries), and it does. Your `timeout` doesn't cover those sleeps. The Google one is a [reported bug](https://github.com/googleapis/python-genai/issues/3479), still open when I looked, where the sum came to almost 60 hours.

## Do retries carry an idempotency key?

No. All 51 requests behind the 500 column arrived without any idempotency header. The Node SDK sent none either.

It's easy to think otherwise, because both Python SDKs create a key inside, with a comment about reusing it between requests. The name of the header is set to `None` though, so the key never leaves:

```python openai 3.76.1 and anthropic 2.25.0, _base_client.py
self._idempotency_header = None
```

What does go out is `x-stainless-retry-count`: 0, then 1, then 2. That says "this is a retry". It doesn't say of what.

Can you add the key yourself? `extra_headers={"Idempotency-Key": "order-42"}` does go out, the same on all three attempts. Whether the server does anything with it is another question:

^ What the official docs say about Idempotency-Key, searched on 24 December 2026
| Endpoint | Status |
|---|---|
| Claude Messages API | Not documented |
| OpenAI Chat Completions and Responses | Not documented |
| OpenAI Agents API: [create an environment](https://developers.openai.com/api/docs/guides/agents-api/environments/lifecycle) | Documented, 24 hours |
| OpenAI Agents API: [send events to a session](https://github.com/openai/openai-openapi/blob/master/openapi.yaml) | Documented for messages, 24 hours |

"Not documented" is all I can say. I didn't call the real APIs, so I don't know if the header is ignored. I wouldn't build on it.

Some tutorials [say](https://theneuralbase.com/openai/learn/advanced/request-idempotency/) `chat.completions.create()` takes an `idempotency_key` argument, with a 24-hour cache. In 3.76.1 that's a `TypeError`. The 24 hours do exist, on those two Agents endpoints. Maybe that's where it got mixed up.

So treat every attempt as a new request. If the first one was slow and not dead, the model may be answering twice. For plain text that's a waste. If the answer triggers something, like an email or a refund, put the protection there: give the job your own ID before the first attempt, and check that ID before you act.

## What I'd set

The numbers are placeholders. Yours depend on how long your real answers take.

```python say it out loud, in every client
anthropic.Anthropic(timeout=anthropic.Timeout(20, connect=3), max_retries=1)

genai.Client(http_options=types.HttpOptions(
    timeout=20_000,                                      # milliseconds
    retry_options=types.HttpRetryOptions(attempts=2)))   # counts the first try

ChatAnthropic(model=..., timeout=20, max_retries=1)
ChatOpenAI(model=..., timeout=20, max_retries=1)

litellm.completion(..., timeout=20, max_retries=1)       # not num_retries

openai.OpenAI(timeout=openai.Timeout(20, connect=3), max_retries=1)
```

Every line sent 2 requests to my server, with a 20 second read timeout. Then the missing piece, a real deadline:

```python the only limit that covers retries, sleeps and pings
async def answer():
    stream = await client.chat.completions.create(model=..., messages=..., stream=True)
    return [chunk async for chunk in stream]

await asyncio.wait_for(answer(), 30)
```

Keep the loop over the stream inside the function. Put `wait_for` around `create()` alone and the clock stops when the stream opens.

1. **Let one layer retry.** SDK, framework, job queue: pick one and set the others to 0. LangChain's 9 requests are 3 times 3, and [someone in their forum](https://forum.langchain.com/t/which-layer-should-own-retries-around-an-llm-call/5804) worked out 27 with a job queue on top.
2. **Give live calls their own client.** On a voice agent, nobody waits out a 600 second read timeout. Set a short limit for the first token and have a backup ready. I wrote about [how to split that time](/notes/llm-failover-lost-tool-calls).
3. **Log attempts and total time per call.** Otherwise three slow attempts look like one slow model.

## What I didn't check

- No real API was called. This is what the clients do, not what the providers do.
- It's one version of each, on a Mac, mostly the sync clients. The Python ones were current on 24 December 2026, the Node one wasn't.
- The 30 and 70 minute figures are calculated from the measured timeout and number of attempts.
- A host that doesn't answer at all hits the connect timeout. Where that's "none", your operating system decides. I didn't time it.
- I read Anthropic's TypeScript SDK but didn't run it. Its comments say the timeout includes the body, except for streams, which get a 5 minute idle limit.

## Quick answers

### What is the default timeout of the OpenAI Python SDK?

600 seconds to read and 5 seconds to connect, with 2 retries, in version 3.76.1. A server that never answers holds the call for about 30 minutes. The 600 seconds is the longest silence between bytes, so a call that keeps receiving something can run longer.

### Why does my LangChain call hang forever?

One likely reason: `ChatOpenAI` and `ChatAnthropic` have no timeout unless you set one. They pass `None` to the SDK, which turns its 600 second default off. Only async streaming has a limit of its own, 120 seconds. Set `timeout=` and `max_retries=` on the model yourself.

### Does max_retries=2 mean 2 or 3 requests?

Three in the OpenAI and Anthropic SDKs: the first try plus two retries. Google's `attempts` counts the first try, so `attempts=2` sends two.

### Does the timeout include retries?

No. In the OpenAI and Anthropic SDKs each attempt gets the full timeout again, plus a short pause in between. For a limit on everything, wrap the async call in `asyncio.wait_for`.

## Sources

- [OpenAI Python SDK 3.76.1, constants](https://github.com/openai/openai-python/blob/v3.76.1/src/openai/_constants.py)
- [OpenAI Python SDK 3.76.1, base client](https://github.com/openai/openai-python/blob/v3.76.1/src/openai/_base_client.py)
- [Anthropic Python SDK 2.25.0, constants](https://github.com/anthropics/anthropic-sdk-python/blob/v2.25.0/src/anthropic/_constants.py)
- [Anthropic Python SDK 2.25.0, base client](https://github.com/anthropics/anthropic-sdk-python/blob/v2.25.0/src/anthropic/_base_client.py)
- [Anthropic: Python SDK, retries and timeouts](https://platform.claude.com/docs/en/cli-sdks-libraries/sdks/python)
- [google-genai 3.12.0, API client](https://github.com/googleapis/python-genai/blob/v3.12.0/google/genai/_api_client.py)
- [Google Cloud: retry strategy](https://docs.cloud.google.com/vertex-ai/generative-ai/docs/retry-strategy?hl=en)
- [langchain-openai 1.8.11, ChatOpenAI](https://github.com/langchain-ai/langchain/blob/langchain-openai%3D%3D1.8.11/libs/partners/openai/langchain_openai/chat_models/base.py)
- [langchain-anthropic 1.9.3, ChatAnthropic](https://github.com/langchain-ai/langchain/blob/langchain-anthropic%3D%3D1.9.3/libs/partners/anthropic/langchain_anthropic/chat_models.py)
- [LiteLLM 1.115.0, constants](https://github.com/BerriAI/litellm/blob/v1.115.0/litellm/constants.py)
- [OpenAI JavaScript SDK 6.49.0, client](https://github.com/openai/openai-node/blob/v6.49.0/src/client.ts)
- [OpenAI JavaScript SDK 7.82.1, client](https://github.com/openai/openai-node/blob/v7.82.1/src/client.ts)
- [HTTPX: timeouts](https://www.python-httpx.org/advanced/timeouts/)
- [OpenAI: OpenAPI spec](https://github.com/openai/openai-openapi/blob/master/openapi.yaml)
