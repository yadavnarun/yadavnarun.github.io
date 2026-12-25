---
name: None, and no reason why
kind: Debugging
short: LangChain's with_structured_output can hand you None and never say why. I sent eleven kinds of bad reply through nine setups to see which ones go quiet.
metaTitle: LangChain with_structured_output Returns None: Why, Fix
metaDesc: Which bad replies make with_structured_output return None, which give a wrong object, and which raise. Tested with fake OpenAI and Claude replies.
h1: Why LangChain's with_structured_output returns None with no error
published: 2026-12-26
updated: 2026-12-26
order: 86
group: Engineering
services: llm-application-development
related: json-repair-truncated-output-wrong-values, llm-stream-cut-off-no-error, claude-reply-cut-off-default-max-tokens-by-framework
---

You're most likely on `method="function_calling"`, and the reply had no usable tool call in it. The model answered in plain text, said nothing, hit the token limit, or wrote broken JSON. LangChain's parser treats all of those as "no tool call" and returns `None`. With a dict or `TypedDict` schema, a wrong tool name does it too. Pass `include_raw=True` and look at `finish_reason`, `tool_calls` and `invalid_tool_calls` to see which one you have.

`None` is the friendlier failure, though. Some bad replies come back as a normal-looking object with a wrong number in it.

## Every bad reply, with function_calling

I put a fake OpenAI and Claude server on my laptop and had it send one bad reply at a time. The replies are made up. The correct answer is always `{"customer": "Ada", "total": 12500}`.

^ What invoke() returns with method function_calling. OpenAI gave the same results on Chat Completions and Responses. Claude is a model that accepts a forced tool call
| Reply | OpenAI, Pydantic | OpenAI, dict or TypedDict | Claude, Pydantic | Claude, dict or TypedDict |
|---|---|---|---|---|
| Plain text answer | **None** | **None** | **None** | **None** |
| Empty answer | **None** | **None** | **None** | **None** |
| Refusal | raises | raises | raises | raises |
| Token limit before the call | **None** | **None** | **None** | **None** |
| Token limit inside `12500` | **None** | **None** | raises | **`total` missing** |
| Broken JSON | **None** | **None** | can't arrive | can't arrive |
| Wrong tool name | raises | **None** | raises | **None** |
| Wrong type, `"a lot"` | raises | **`"a lot"`** | raises | **`"a lot"`** |
| Missing field | raises | **`total` missing** | raises | **`total` missing** |
| Two tool calls | **first one only** | **first one only** | **first one only** | **first one only** |

"Can't arrive" is because Claude's API sends tool input as an object, so there's no text to break. For the cut-off call I had to guess what that object looks like. I sent only the finished field.

A refusal raises `ModelRefusalError` (on OpenAI its subclass `OpenAIRefusalError`), a wrong tool name `OutputParserException`, and bad fields a Pydantic `ValidationError`.

Dict and `TypedDict` gave the same result every time, so they share a column. Nothing checks their fields: the docs say both ["require manual validation"](https://docs.langchain.com/oss/python/langchain/models).

The last row bothers me most. Two invoices in, one invoice out, no warning. On OpenAI, LangChain sends `parallel_tool_calls: false`, so it takes a model or proxy that ignores that. On Claude it sends nothing of the kind. I checked the request, and Anthropic says [parallel tool use is on by default](https://platform.claude.com/docs/en/agents-and-tools/tool-use/parallel-tool-use). If your text can hold several invoices, make the schema a list of them.

### Newer Claude models raise instead

Some models, Opus 5.6 and Sonnet 5.6 among them, don't accept a forced tool call. For those, and whenever thinking is on, LangChain [adds a check](https://github.com/langchain-ai/langchain/blob/langchain-anthropic%3D%3D1.9.3/libs/partners/anthropic/langchain_anthropic/chat_models.py#L3041-L3052) that raises `OutputParserException` when there's no tool call. So the first two rows and "token limit before the call" raise. The wrong tool name with a dict schema is still `None`.

The message always blames unforced tool calling, even when the real cause was `max_tokens`.

## json_schema and json_mode

These read the answer from the text, so "no tool call" isn't a thing. Most bad replies raise. These are the ones that don't:

^ invoke() with json_schema and json_mode, OpenAI and Claude. Plain text, empty, refusal, a limit hit before the answer and an unquoted twelve all raise everywhere
| Reply | Pydantic | dict or TypedDict |
|---|---|---|
| Limit inside `12500`, OpenAI Chat Completions | raises | raises |
| Limit inside `12500`, OpenAI Responses | **`total: 125`** in json_mode, raises in json_schema | **`total: 125`** |
| Limit inside `12500`, Claude json_schema | **`total: 125`** | **`total: 125`** |
| Closed with `]` instead of `}` | raises | **None** |
| Wrong type, `"a lot"` | raises | **`"a lot"`** |
| Missing field | raises | **`total` missing** |
| Two JSON objects in the text | raises in OpenAI json_schema, else **first one only** | **first one only** |

What raises is mostly `OutputParserException`. OpenAI's json_schema with a Pydantic class gives you `ValidationError` or a plain `ValueError`, and a token limit on Chat Completions is `LengthFinishReasonError`. On Claude, `json_mode` gives you a warning and json_schema.

Read the third row again if you use Claude. You have a Pydantic class, the reply is cut off, and you get a valid `Invoice` with 125 in it. LangChain [closes unfinished JSON](https://github.com/langchain-ai/langchain/blob/langchain-core%3D%3D1.9.6/libs/core/langchain_core/utils/json.py#L128-L145) before Pydantic sees it. [Repaired JSON with wrong values](/notes/json-repair-truncated-output-wrong-values) has its own note.

In json_schema mode the provider can enforce the schema on its side, so a wrong type should be rare there. For OpenAI with a dict or `TypedDict`, [that's off](https://reference.langchain.com/python/langchain-openai/chat_models/base/ChatOpenAI/with_structured_output) unless you pass `strict=True`.

## Where the None comes from

```diagram The path of a broken tool call
 reply with arguments '{"customer": "Ada", "total": 125'
        │
        ▼
 json.loads fails ──► call goes into message.invalid_tool_calls
        │
        ▼
 message.tool_calls is []
        │
        ▼
 parser: "no tool calls" ──► return None
        │
        ▼
 nobody looks at invalid_tool_calls or finish_reason
```

In langchain-core 1.9.6 and langchain-openai 1.8.11:

- **The broken call is set aside**, not raised: [`base.py` lines 254 to 261](https://github.com/langchain-ai/langchain/blob/langchain-openai%3D%3D1.8.11/libs/partners/openai/langchain_openai/chat_models/base.py#L254-L261).
- **Pydantic schema:** `if not json_results: return None`, [`openai_tools.py` lines 339 to 341](https://github.com/langchain-ai/langchain/blob/langchain-core%3D%3D1.9.6/libs/core/langchain_core/output_parsers/openai_tools.py#L339-L341).
- **Dict schema:** [lines 279 to 292](https://github.com/langchain-ai/langchain/blob/langchain-core%3D%3D1.9.6/libs/core/langchain_core/output_parsers/openai_tools.py#L279-L292) keep the calls with the right name and return `None` if nothing is left. The Pydantic parser raises "Unknown tool type" there.
- **The wrong bracket:** the JSON repair gives up with `return None` on [line 108 of `utils/json.py`](https://github.com/langchain-ai/langchain/blob/langchain-core%3D%3D1.9.6/libs/core/langchain_core/utils/json.py#L103-L108), and with a dict schema nothing checks that.

So the parser does what its docstring says. The trouble is that `with_structured_output` promises that a parsing error "will be raised", and as far as this parser is concerned, there wasn't one.

### Am I on function_calling?

`ChatOpenAI` uses json_schema by default [since 0.3.0](https://reference.langchain.com/python/langchain-openai/chat_models/base/ChatOpenAI/with_structured_output). You still land on function_calling if you ask for it, or if the model name starts with `gpt-3` or `gpt-4-`, or is exactly `gpt-4`. The switch by name comes with a warning. `ChatAnthropic` uses function_calling by default. So do LangChain's DeepSeek, Fireworks, Groq, Mistral, OpenRouter and xAI packages, going by their source on master. I didn't run those.

There's one `None` left on the OpenAI default. If you pass `tools=` and the model calls one of them, a Pydantic schema gives you `None`. The docs do tell you to use `include_raw=True` there.

## What include_raw=True shows you

You'd expect `parsing_error` to explain it. For most of these it's `None` as well:

^ The dict you get with include_raw=True and function_calling on OpenAI
| What happened | parsed | parsing_error | What gives it away |
|---|---|---|---|
| Plain text answer | None | **None** | `raw.tool_calls` is empty, `raw.text` isn't |
| Empty answer | None | **None** | Both empty, normal finish reason |
| Token limit | None | **None** | The finish reason |
| Broken JSON | None | **None** | `raw.invalid_tool_calls` has the call |
| Wrong tool name, dict schema | None | **None** | `raw.tool_calls` has another name |
| Two tool calls | the first | **None** | `len(raw.tool_calls)` is 2 |
| Wrong type or missing field, Pydantic | None | `ValidationError` | The error itself |

The finish reason has three spellings in `raw.response_metadata`: `finish_reason: "length"` on Chat Completions, `incomplete_details: {"reason": "max_output_tokens"}` on Responses, `stop_reason: "max_tokens"` on Claude.

`include_raw=True` doesn't catch everything. With OpenAI's json_schema and a Pydantic class, the OpenAI SDK parses first, and if that fails it raises before LangChain has a message to give you. That's an [open issue](https://github.com/langchain-ai/langchain/issues/41688) for Responses. The check for newer Claude models raises early too.

## A wrapper that raises with the reason

```python the core of structured_or_raise.py
if stops & CUT:
    fail("cut_off", "the reply hit the token limit, so any value in it is suspect")
if broken:                                        # raw.invalid_tool_calls
    fail("broken_json", f"{broken[0]['name']} arguments: {str(broken[0]['args'])[:200]}")
if calls and parsed is None and not isinstance(error, ValidationError):
    fail("other_tool", f"the model called {calls}")
if parsed is None:
    fail("no_answer", f"stopped with {sorted(stops)}, no tool call, the model said: {text[:200]!r}")
if len(calls) > 1:
    fail("extra_answers", f"{len(calls)} tool calls, LangChain keeps only one")
if not calls and not is_json(raw, text):
    fail("repaired_json", f"LangChain closed or cut this JSON to make it parse: {text[-200:]!r}")
```

That's shortened. [The file](/notes/structured_or_raise.py) also handles refusals and bad fields. You use it like this:

```python instead of llm.with_structured_output(Invoice).invoke(text)
from structured_or_raise import structured_or_raise, check

invoice = structured_or_raise(llm, Invoice, text)

# async, or your own chain
chain = llm.with_structured_output(Invoice, include_raw=True)
invoice = check(await chain.ainvoke(text))
```

The same bad replies now say what's wrong:

```text real output
no_answer: stopped with ['stop'], no tool call, the model said: 'I could not find an invoice in this text.'
cut_off: the reply hit the token limit, so any value in it is suspect
broken_json: Invoice arguments: {"customer": "Ada", "total": twelve}
other_tool: the model called ['InvoiceData']
extra_answers: 2 tool calls, LangChain keeps only one
```

With the Pydantic class, every bad reply in both tables raised. I also cut the JSON after each of its first 34 characters, once with an honest finish reason and once with one that claims everything is fine. No cut reply came back as a value. Good replies in a code fence, with text around the fence, or with emoji still passed.

It doesn't check fields for a dict or `TypedDict`, so use a Pydantic class. And don't retry on `cut_off` with the same limit, because it'll most likely get cut again. [Check what your limit is](/notes/claude-reply-cut-off-default-max-tokens-by-framework) first.

## Streaming is quieter

With `.stream()` you don't get `None`. Usually your loop just never runs. That includes a case where `invoke()` raises: a wrong type or missing field with a Pydantic class yields nothing and no error, in every setup except OpenAI's json_schema. The streaming code [always parses in partial mode](https://github.com/langchain-ai/langchain/blob/langchain-core%3D%3D1.9.6/libs/core/langchain_core/output_parsers/transform.py#L142), and partial mode [skips validation errors](https://github.com/langchain-ai/langchain/blob/langchain-core%3D%3D1.9.6/libs/core/langchain_core/output_parsers/openai_tools.py#L373-L377). There's no strict pass at the end.

The cut-off gets worse too. With function_calling, the last streamed object was a valid `Invoice` with `total: 125`, on OpenAI and Claude. On Chat Completions, a refusal streamed that way was silent as well. If you're going to act on the object, use `invoke()`. There's more in [streams that end early](/notes/llm-stream-cut-off-no-error).

## Does create_agent do better?

Mostly. `create_agent(response_format=...)` has two strategies, and I ran both on langchain 1.7.1:

^ create_agent with a Pydantic response_format
| Reply | ProviderStrategy | ToolStrategy, agent has no tools | ToolStrategy, agent has a tool |
|---|---|---|---|
| Plain text, empty, or refusal | raises | asks the model again | **None** |
| Token limit before the call | raises | asks again | **None** |
| Broken JSON, OpenAI | raises | asks again | **None** |
| Wrong type or missing field | raises | asks again | asks again |
| Two answers | raises | asks again | asks again |

The `None` sits in `result["structured_response"]`. [No tool calls means the agent is done](https://github.com/langchain-ai/langchain/blob/langchain%3D%3D1.7.1/libs/langchain_v1/langchain/agents/factory.py#L2168-L2171), so it stops. The docs [mention this for refusals](https://docs.langchain.com/oss/python/langchain/structured-output). Check that key before you use it.

"Asks again" has no small limit. When my fake model kept answering in text, the agent kept asking until it hit the recursion limit I'd set. [The default is 9,999](/notes/ai-agent-infinite-loop-default-step-limits).

## Is LangChain fixing it?

Not that I can see. On 26 December 2026 I found:

- [Issue 41605](https://github.com/langchain-ai/langchain/issues/41605), the wrong tool name with a dict schema: open since October. A [pull request](https://github.com/langchain-ai/langchain/pull/41676) that raises instead was closed by a bot within a minute, because its author wasn't assigned to the issue.
- [Issue 42136](https://github.com/langchain-ai/langchain/issues/42136), the cut-off reply: closed by a bot after 12 seconds because it looked automated. It still happens.
- [Pull request 42537](https://github.com/langchain-ai/langchain/pull/42537), a draft: marks a streamed tool call that was cut off as invalid once the stream ends. I tried its parsing change on a copy of 1.9.6. `.stream()` still ended on 125, with no error.

For Gemini I only read code, because I didn't have the package. In [langchain-google-genai 4.6.1](https://github.com/langchain-ai/langchain-google/blob/libs/genai/v4.6.1/libs/genai/langchain_google_genai/chat_models.py#L6651-L6684), function_calling uses the same two parsers from langchain-core, so I'd expect the same `None`. An [older issue](https://github.com/langchain-ai/langchain-google/issues/1207), since closed, reported exactly that with `MALFORMED_FUNCTION_CALL` as the finish reason. The default there is json_schema now.

## What I'd do

1. **OpenAI:** stay on the default json_schema with a Pydantic class. Apart from `tools=`, I couldn't get a `None` or a wrong object out of `invoke()`.
2. **Claude:** pass `method="json_schema"` with a Pydantic class, and use the wrapper, because of the 125.
3. **Stuck on function_calling:** use `include_raw=True` with the wrapper.
4. **Don't write `if result:` and move on.** That turns a token limit into a missing record.

## Limits

- One version of each: langchain 1.7.1, langchain-core 1.9.6, langchain-openai 1.8.11, langchain-anthropic 1.9.3, on Python 3.12. They were the newest on PyPI when I checked.
- A fake server shows what LangChain does with a bad reply. It says nothing about how often a real model sends one.

[structured_output_none_table.py](/notes/structured_output_none_table.py) prints these tables for your versions, with no API key: `python structured_output_none_table.py`. Add `--raw`, `--stream`, `--agent` or `--wrapper` for the rest.

## Sources

- [LangChain docs: models, structured output](https://docs.langchain.com/oss/python/langchain/models)
- [LangChain docs: structured output in agents](https://docs.langchain.com/oss/python/langchain/structured-output)
- [LangChain reference: ChatOpenAI.with_structured_output](https://reference.langchain.com/python/langchain-openai/chat_models/base/ChatOpenAI/with_structured_output)
- [langchain-core 1.9.6: tool call parsers](https://github.com/langchain-ai/langchain/blob/langchain-core%3D%3D1.9.6/libs/core/langchain_core/output_parsers/openai_tools.py)
- [langchain-core 1.9.6: partial JSON parser](https://github.com/langchain-ai/langchain/blob/langchain-core%3D%3D1.9.6/libs/core/langchain_core/utils/json.py)
- [langchain issue 41605: wrong tool name gives None](https://github.com/langchain-ai/langchain/issues/41605)
- [langchain issue 42136: cut-off reply gives None](https://github.com/langchain-ai/langchain/issues/42136)
- [langchain issue 41688: include_raw loses incomplete replies on Responses](https://github.com/langchain-ai/langchain/issues/41688)
- [langchain-google issue 1207: None on MALFORMED_FUNCTION_CALL](https://github.com/langchain-ai/langchain-google/issues/1207)
