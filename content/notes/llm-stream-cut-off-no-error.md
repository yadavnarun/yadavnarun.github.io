---
name: The stream that stopped halfway
kind: Experiment
short: I cut LLM streams in the middle of a tool call and wrote down which SDK calls raise, which stay quiet, and which agent loop refunds 12 instead of 1250.
metaTitle: LLM Stream Cut Off With No Error: What Each SDK Does
metaDesc: Dropped sockets raise. Clean early ends often don't, and a cut tool call can still run. Tested on OpenAI, Anthropic, Gemini, LangChain and LiteLLM.
h1: Your LLM stream got cut off and nothing raised an error
published: 2026-12-26
updated: 2026-12-26
order: 16
group: Engineering
services: llm-application-development, voice-ai-agents
related: llm-sdk-default-timeouts-retries, json-repair-truncated-output-wrong-values, llm-failover-lost-tool-calls, agent-tests-that-pass-without-testing, opentelemetry-failed-to-detach-context-llm-streaming, input-tokens-include-cached-tokens-by-sdk, user-closes-chat-does-ai-agent-keep-running, langchain-with-structured-output-returns-none-no-error, no-low-surrogate-in-string-surrogates-not-allowed-llm-api
---

It depends on how the stream dies. When the connection broke in the middle of a chunked response, every SDK call I tested raised an error. When the HTTP response ended cleanly but too early, most stayed quiet and handed me half an answer. With a tool call in flight that's dangerous: a streamed LangChain agent ran `refund(amount=12)` when the model was still writing `1250`. Before you run a tool, check for the finish signal and parse the arguments strictly.

**The cut is synthetic.** I wrote a fake server that stops on purpose. This shows what the client libraries do when it happens. It says nothing about how often it happens to you.

## What each call does

The fake model always wants the same thing: `refund(order_id="A1", amount=1250)`. The server stops right after it has sent `"amount": 12`. "Clean end" means the HTTP response is finished properly. "Dropped" means the socket closes without the closing chunk.

^ Tool call cut right after "amount": 12. The tool was not marked strict. Versions are listed at the end
| Call | Clean early end | Dropped |
|---|---|---|
| Anthropic Python, `stream=True` | no error, no `stop_reason` | raises |
| Anthropic Python, `get_final_message()` | **no error, `input` is `{'order_id': 'A1', 'amount': 12}`** | raises |
| Gemini Python, `generate_content_stream` | no error, half the text, no `finish_reason` | raises |
| LangChain `ChatAnthropic.stream` | **no error, `tool_calls` says `amount: 12`** | raises |
| LangChain `ChatOpenAI.stream` | **no error, `tool_calls` says `amount: 12`** | raises |
| LiteLLM, Anthropic or OpenAI chat behind it | raises | raises |
| OpenAI Node, chat, `stream: true` | no error, `finish_reason` null | raises |
| OpenAI Node, chat, `finalChatCompletion()` | raises | raises |
| OpenAI Node, Responses, `stream: true` | no error, no `response.completed` | raises |
| OpenAI Node, Responses, `finalResponse()` | no error, `status` is `in_progress` | raises |
| OpenAI Python, chat, `stream=True` | no error, `finish_reason` None | raises |
| OpenAI Python, chat, `get_final_completion()` | no error, `finish_reason` None | raises |
| OpenAI Python, Responses, `stream=True` | no error, no `response.completed` | raises |
| OpenAI Python, Responses, `get_final_response()` | raises | raises |

Look at the two OpenAI libraries. In Python the Responses helper raises and the chat helper doesn't. In Node it's the other way round. So "the final-result helper checks it for me" isn't a rule you can carry from one to the other.

The raw loops staying quiet is documented, at least for one API. OpenAI's [Responses streaming guide](https://developers.openai.com/api/docs/guides/streaming-responses) says: "The iterator can return without an exception even when the response is unfinished."

The bold rows worry me most. With OpenAI's own helpers you're left holding the string `{"order_id": "A1", "amount": 12`, and `json.loads` blows up on it. Anthropic's Python helper and LangChain parse for you, with a parser that accepts unfinished JSON. That's handy for showing arguments while they arrive. After a cut it turns half a number into a normal number.

Marking the tool `strict` changes one row. OpenAI's Python chat helper then parses too: `parsed_arguments` said 12 while streaming, and `get_final_completion()` raised on the broken JSON. It still doesn't check the finish signal. When I cut after the last argument but before the finish, it returned quietly.

## Does the tool really run?

I gave the same cut stream to agent loops that run tools by themselves:

^ Same cut, clean early end. What the loop did with the refund tool
| Agent loop, streaming | Tool ran? | What happened next |
|---|---|---|
| Anthropic Python `tool_runner(stream=True)` | no | stops quietly, the last message is the unfinished tool call |
| LangChain `create_agent`, Anthropic | **yes, with 12** | tells the model "refunded" and carries on |
| LangChain `create_agent`, OpenAI chat | **yes, with 12** | tells the model "refunded" and carries on |
| OpenAI Agents SDK, chat | no | tells the model the tool failed |
| OpenAI Agents SDK, Responses | no | raises `ModelBehaviorError` |
| OpenAI Node `runTools`, chat | no | raises |
| Pydantic AI, Anthropic, OpenAI chat or Responses | no | tells the model the JSON was invalid |

I never set a streaming flag on the LangChain model. Calling the agent with `stream_mode="messages"`, which you do to show tokens live, was enough.

It gets sneakier with optional arguments. I made `amount` optional with a default of 0 and cut just before it. LangChain ran `refund("A1", 0)`. Schema validation can't catch that, because nothing required is missing. Now picture the missing field being `dry_run`.

This one is known. There's an [open LangChain issue](https://github.com/langchain-ai/langchain/issues/41285) from October, and [agent-cutoff-bench](https://github.com/simin-yuan/agent-cutoff-bench) (now archived and moved into agent-faultbench) already showed LangGraph writing 16 of 40 lines to a file this way, in Python and JavaScript. That bench is about agent frameworks on OpenAI-style APIs. The SDK calls underneath, Anthropic, Gemini, LiteLLM and Pydantic AI are what I'm adding.

## Why one cut raises and the other doesn't

```diagram Same missing half, two different endings
 chunked response
   data... data...  [closing chunk]   ->  HTTP says complete   ->  loop just ends
   data... data...  (socket closes)   ->  HTTP says incomplete ->  SDK raises

 no length, no chunks ("read until I hang up")
   data... data...  (socket closes)   ->  HTTP says complete   ->  loop just ends
```

The error comes from the HTTP layer, and that only knows about bytes. A [chunked response](https://www.rfc-editor.org/rfc/rfc9112#section-8) without its closing chunk is incomplete, so the HTTP library complains. If something in the middle loses the model but closes its own response politely, the bytes add up.

The third line is easy to miss. A response with no length and no chunks ends when the connection does, and [the HTTP spec](https://www.rfc-editor.org/rfc/rfc9112#section-6.3) says there is "no way to distinguish" a finished one from one interrupted by network failure. I tested that as well, and every call did the same as with the clean end. So there a dropped socket is silent too, at least over plain HTTP, which is what I ran.

Where would you get such a response? HTTP/1.0 [has no chunks](https://www.rfc-editor.org/rfc/rfc9112#section-6.1), and nginx talked HTTP/1.0 to the server behind it [by default before 1.29.7](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_http_version). If you host a model behind an older nginx, I'd expect a crashed model server to look like a finished answer. That's my reading of the two documents. I didn't test nginx.

People do report streams that stop short. [This one](https://github.com/anthropics/anthropic-sdk-typescript/issues/842) is from a large tool call that ended in the middle of the JSON with no `message_stop`. The reporter later tied it to a remote MCP server attached to the request. It was closed as stale, without a confirmed cause.

## The guard

Every API has a signal that says "the model is done":

^ What to look for before you trust the result
| API | Finish signal |
|---|---|
| Anthropic Messages | `stop_reason` in `message_delta`, then [`message_stop`](https://platform.claude.com/docs/en/build-with-claude/streaming) |
| Gemini | [`finishReason`](https://ai.google.dev/api/generate-content) on the candidate. Empty means the model "has not stopped generating tokens" |
| OpenAI chat | [`finish_reason`](https://developers.openai.com/api/reference/resources/chat/subresources/completions/streaming-events) on the choice |
| OpenAI Responses | [`response.completed`](https://developers.openai.com/api/docs/guides/streaming-responses). `response.incomplete` and `response.failed` also end it, badly |

The signal alone isn't enough. In the LangChain issue, somebody's proxy reported a dropped upstream as `finish_reason: "stop"`. So I added a fourth ending to the server that lies: half the arguments, then a perfectly normal finish. Anthropic's `tool_runner` ran the refund with 12 on that one, and LangChain did again.

So check three things: the signal is there, the reason is a good one, and the arguments are complete JSON. [stream_guard.py](/notes/stream_guard.py) does that for all four APIs in under 80 lines:

```python works the same with async for
from stream_guard import StreamGuard

guard = StreamGuard()
for event in client.chat.completions.create(model=model, messages=messages, tools=tools, stream=True):
    guard.feed(event)
    ...                                  # show the text as usual
for call in guard.tool_calls():          # raises StreamCut if anything is off
    run(call["name"], call["args"])
```

```text what it says about the clean end, and about the lie
StreamCut: the stream ended before the model said it was done
StreamCut: half-finished arguments for refund: '{"order_id": "A1", "amount": 12'
```

Feed it the raw events. Once a helper has parsed the arguments for you, the evidence can be gone.

Then I cut the stream after every single byte, for all four formats, with both quiet endings. That's about 10,000 cuts. The guard never returned a wrong amount. It returned the call only when the finish signal had arrived, and then it was always 1250.

If you use LangChain, you can stop the run before the tool:

```python a LangChain middleware that refuses unfinished calls
from langchain.agents import create_agent
from langchain.agents.middleware import after_model
from stream_guard import GOOD, StreamCut

@after_model
def refuse_cut_off_calls(state, runtime):
    msg = state["messages"][-1]
    meta = msg.response_metadata
    reason = meta.get("finish_reason") or meta.get("stop_reason")
    if msg.tool_calls and reason not in GOOD:
        raise StreamCut(f"tool call in a stream that ended with {reason}")

agent = create_agent(model, tools=tools, middleware=[refuse_cut_off_calls])
```

With it, the refund of 12 didn't run on either quiet ending, with OpenAI chat, OpenAI Responses or Anthropic. It doesn't catch the lie, because it only looks at the reason. With Anthropic and Responses the raw string is still in `msg.content`, so you could parse that too. With OpenAI chat it's gone. If you can live without streaming on turns that have tools, LangChain models also take `disable_streaming="tool_calling"`. The bench above found that its non-streaming LangGraph runs didn't execute the cut call.

## After you catch it

- **No tool ran in this turn and the user saw nothing:** ask again.
- **The user already saw or heard half a sentence:** a retry can say something different. On a voice call, plan a line for that, like "sorry, let me check that again".
- **A tool ran earlier in the turn:** keep its result in the history and retry from there. Starting over could run it twice.
- **Log it as its own thing.** Status is 200 and there's no exception, so your error rate won't move. Count streams with no finish signal.

For anything that moves money, I'd also have the tool check the amount against the order. The guard protects you from a cut stream. It doesn't protect you from a model that's wrong.

## Cut at every byte

I ran the same sweep on two helpers that stay quiet, and on the LangChain agent. The exact numbers belong to my fake stream, so look at the pattern:

^ One clean cut after every byte of the stream
| Call | Cuts | Raised | Quiet and unfinished | Finish signal there |
|---|---|---|---|---|
| Anthropic Python, `get_final_message()` | 1,138 | 247 | **838** | 53 |
| OpenAI Python, chat, `get_final_completion()` | 1,135 | 299 | **821** | 15 |

They raise only if the cut comes before the first event, and then it's a bare `AssertionError`. The LangChain agent ran the refund with 12 on 140 of the 1,138 Anthropic cuts and 211 of the 1,135 OpenAI ones.

A cut in the middle of an event was just as quiet as one between two events, because these clients throw away the unfinished event at the end, as [the SSE spec](https://html.spec.whatwg.org/multipage/server-sent-events.html#event-stream-interpretation) says they should. Gemini's Python SDK was different: it raised `UnknownApiResponseError` in the middle of an event and stayed quiet only between them.

## Limits, and how to run it

- One tool call and one fake server on localhost, plain HTTP. No real provider was involved, so I can't tell you which ones cut streams or when. The spec says TLS can tell a proper close from an improper one, so the no-length case may look different over HTTPS.
- One version each: anthropic 2.25.0, google-genai 3.12.0, langchain 1.7.1 with langchain-core 1.9.6, litellm 1.115.0, openai 3.76.1, openai-agents 0.30.0, pydantic-ai-slim 2.84.0, on Python 3.12.
- The Node runs used `openai` 6.49.0, which isn't the latest. I read the source of 7.82.1: the chat check is still there and the Responses helper still has none. I didn't run it.
- This may change soon. There's an open [issue](https://github.com/openai/openai-python/issues/4063) for OpenAI's chat helper, an open [pull request](https://github.com/anthropics/anthropic-sdk-python/pull/2180) that makes Anthropic's helpers raise, and a [draft one](https://github.com/langchain-ai/langchain/pull/42537) that marks LangChain's cut calls invalid.
- LiteLLM raised on 1.115.0. An open [pull request from September](https://github.com/BerriAI/litellm/pull/42140) describes cut streams coming out as `finish_reason: "stop"`, so check it on yours.
- I didn't test a connection that goes silent without closing. That one is about [timeouts](/notes/llm-sdk-default-timeouts-retries).
- The guard treats a call with no arguments at all as `{}`, because a tool without arguments can look like that. A lie that lands before the first argument gets through, so check the arguments against your schema too.
- It reads the first choice only, and it refuses Gemini's streamed partial arguments, which the SDK says the Gemini API doesn't support anyway.

[cut-stream-server.py](/notes/cut-stream-server.py) is the fake server, standard library only. The model name picks the ending: `full`, `clean`, `close`, `drop`, `lie`, or `clean-417` to cut after byte 417. Point your own app at it and see what it does.

```bash
python cut-stream-server.py          # http://127.0.0.1:8399
python cut-stream-matrix.py clean    # in a second terminal
```

[cut-stream-matrix.py](/notes/cut-stream-matrix.py) runs the Python rows and skips packages you don't have. [cut-stream-matrix.mjs](/notes/cut-stream-matrix.mjs) runs the Node ones.

## Quick answers

### Is a missing [DONE] proof that the stream was cut?

I wouldn't use it as the test. The OpenAI Python client stops at `[DONE]` but doesn't tell you whether it saw one, and the Anthropic and Gemini streams in my test don't have it at all. Check `finish_reason` or the API's own finish event.

### Does turning on SDK retries help?

It didn't for me. With default retry settings, the OpenAI and Anthropic Python helpers sent exactly one request on the quiet ending, and also one on the dropped socket, where they raised. Once the stream has started, asking again is your job.

### Is this the same as hitting max_tokens?

No. At the token limit the model tells you: `finish_reason` is `length`, or `stop_reason` is `max_tokens`. The half-written tool call looks the same though, so the guard refuses both.

## Sources

- [OpenAI: streaming API responses](https://developers.openai.com/api/docs/guides/streaming-responses)
- [OpenAI: chat completion streaming events](https://developers.openai.com/api/reference/resources/chat/subresources/completions/streaming-events)
- [Anthropic: streaming messages](https://platform.claude.com/docs/en/build-with-claude/streaming)
- [Google: Gemini generateContent reference](https://ai.google.dev/api/generate-content)
- [RFC 9112: HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112)
- [WHATWG: server-sent events](https://html.spec.whatwg.org/multipage/server-sent-events.html#event-stream-interpretation)
- [nginx: proxy_http_version](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_http_version)
- [openai-python issue 4063: incomplete result after an early EOF](https://github.com/openai/openai-python/issues/4063)
- [anthropic-sdk-python pull request 2180: reject incomplete streaming results](https://github.com/anthropics/anthropic-sdk-python/pull/2180)
- [anthropic-sdk-typescript issue 842: streams without message_stop](https://github.com/anthropics/anthropic-sdk-typescript/issues/842)
- [langchain issue 41285: truncated tool-call arguments](https://github.com/langchain-ai/langchain/issues/41285)
- [litellm pull request 42140: strict_stream_completion](https://github.com/BerriAI/litellm/pull/42140)
- [agent-cutoff-bench](https://github.com/simin-yuan/agent-cutoff-bench)
