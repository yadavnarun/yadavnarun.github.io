---
name: What the model sees from your tool
kind: Experiment
short: Return a datetime, a Pydantic model, None or an empty list from an agent tool, and the model may get Python code or nothing at all. I captured the exact text in four frameworks.
metaTitle: Agent Tool Returns Python Repr, Not JSON: What the LLM Sees
metaDesc: A datetime in your tool result can turn the whole thing into Python repr, and an empty list into no text. Captured from real requests in 4 frameworks.
h1: What the model sees when your tool returns a datetime, None or an empty list
published: 2026-12-25
updated: 2026-12-25
order: 71
group: Engineering
services: llm-application-development
related: json-dumps-unicode-tool-result-tokens, agent-tool-raises-exception-crash-or-message, mcp-tool-result-too-large-1048576-byte-limit, tool-docstring-args-description-sent-to-model-by-framework, agent-tool-returns-image-base64-text-or-omitted-by-framework
---

It depends on the framework. In LangChain, one `datetime` or `Decimal` inside a dict turns the whole result from JSON into Python repr, like `{'due': datetime.datetime(2026, 12, 25, 9, 30)}`. The OpenAI Agents SDK sends Python text even for a plain dict. Pydantic AI and the MCP Python SDK send JSON. An empty list reaches the model as no text at all in LangChain and Pydantic AI. The safe move is to return a JSON string yourself.

## The exact text, by return type

I ran each framework's real agent loop against a dummy LLM server on my laptop and copied the tool result out of the HTTP request it sent. For MCP, it's the text in the server's reply. All values are made up. `DT` stands for `datetime.datetime(2026, 12, 25, 9, 30)`, to keep the table readable.

^ Text sent for each return value. langchain-core 1.9.6, mcp 2.4.1, openai-agents 0.30.0, pydantic-ai-slim 2.84.0, all captured on 25 December 2026.
| Tool returns | LangChain | MCP server | OpenAI Agents | Pydantic AI |
|---|---|---|---|---|
| plain dict | `{"id": 7, "ok": true, "note": null}` | `{"id":7,"ok":true,"note":null}` | `{'id': 7, 'ok': True, 'note': None}` | `{"id":7,"ok":true,"note":null}` |
| dict with a datetime | `{'id': 7, 'ok': True, 'due': DT}` | `{"id":7,"ok":true,"due":"2026-12-25T09:30:00"}` | `{'id': 7, 'ok': True, 'due': DT}` | `{"id":7,"ok":true,"due":"2026-12-25T09:30:00"}` |
| dict with a Decimal | `{'id': 7, 'ok': True, 'amt': Decimal('10.50')}` | `{"id":7,"ok":true,"amt":"10.50"}` | `{'id': 7, 'ok': True, 'amt': Decimal('10.50')}` | `{"id":7,"ok":true,"amt":"10.50"}` |
| Pydantic model | `id=7 due=DT` | `{"id":7,"due":"2026-12-25T09:30:00"}` | `id=7 due=DT` | `{"id":7,"due":"2026-12-25T09:30:00"}` |
| list of two models | `[Order(id=7, due=DT), Order(id=8, due=DT)]` | two text blocks, one JSON object each | `[Order(id=7, due=DT), Order(id=8, due=DT)]` | one JSON array |
| dataclass | `Row(id=7, ok=True)` | `{"id":7,"ok":true}` | `Row(id=7, ok=True)` | `{"id":7,"ok":true}` |
| enum | `Status.OPEN` | `"open"` | `Status.OPEN` | `open` |
| bare datetime | `2026-12-25 09:30:00` | `"2026-12-25T09:30:00"` | `2026-12-25 09:30:00` | `2026-12-25T09:30:00` |
| non-ASCII dict | `{"city": "दिल्ली", "name": "Zoë"}` | `{"city":"दिल्ली","name":"Zoë"}` | `{'city': 'दिल्ली', 'name': 'Zoë'}` | `{"city":"दिल्ली","name":"Zoë"}` |

The enum is a plain `Enum`. A `str` enum returned on its own came out as `open` in all four.

LangChain gave the same text through OpenAI Chat Completions, OpenAI Responses and Anthropic. OpenAI Agents gave the same text on both OpenAI APIs. Pydantic AI matched on both OpenAI APIs too. On Anthropic it wraps the text in blocks, and a list becomes one block per item.

The LangChain column is the sneaky one. Say your tool returns clean JSON today. Add a `due` column to the query and every quote, `true` and `null` in the result changes, with no error and no warning.

Every non-ASCII row came through readable here. If you call `json.dumps` yourself, that's on you: [the default escapes it and costs up to 7x more tokens](/notes/json-dumps-unicode-tool-result-tokens).

## Empty results: where the text disappears

This is the part I'd fix first. "I searched and found nothing" is an answer, and in several setups the model never gets it.

^ What is sent for an empty result. "Typed" means the MCP tool has a return annotation like list[Order]. A bare list counts as no annotation.
| Setup | None | Empty list | Empty string |
|---|---|---|---|
| LangChain | `null` | **a list with no text in it** | **empty text** |
| MCP server, typed | **no text block** | `[]` | **one block, empty text** |
| MCP server, no annotation | **no text block** | **no text block** | **one block, empty text** |
| MCP server, typed, read by OpenAI Agents | `[]` | `[]` | **one block, empty text** |
| OpenAI Agents | `None` | `[]` | **empty text** |
| Pydantic AI on Anthropic | `null` | **empty text** | **one block, empty text** |
| Pydantic AI on OpenAI | **empty text** | **empty text** | **empty text** |

Three things surprised me:

- LangChain's `[]` is a real JSON array of zero content parts, so `"content": []`. The two characters `[]` never reach the model as text.
- Through MCP into OpenAI Agents, `None` arrives as `[]`. "The tool returned nothing" and "the search found nothing" look the same.
- In MCP, a `None` inside a list vanishes. A tool typed `list[str | None]` returning `["a", None, "b"]` sends two text blocks, `a` and `b`. The full list is only in `structuredContent`.

That last field matters. MCP servers can send a second, structured copy next to the text. For the typed `None` it held `{"result": null}`. Whether the model sees it is up to the client. OpenAI Agents ignores it unless you set `use_structured_content=True`. Pydantic AI's source prefers it when all the visible blocks are text. I read that one and didn't run it.

## Why each one does it

I traced these in the installed packages, so the line numbers are for the versions above.

^ Where the text gets decided
| Package | File and line | What it does |
|---|---|---|
| langchain-core | `tools/base.py` 1482 to 1484 | tries `json.dumps(content)`, on any exception returns `str(content)` |
| langchain-core | `tools/base.py` 1449 | `all(...)` over an empty list is true, so `[]` counts as ready-made message content |
| mcp | `mcpserver/utilities/func_metadata.py` 691 to 712 | `None` becomes zero blocks, lists are split per item, strings pass as they are, the rest goes through `pydantic_core.to_json` |
| mcp | same file, 261 to 263 | adds a `[]` text block, only when the tool has an output schema |
| openai-agents | `agents/items.py` 1068 | `str(output)`, unless it's a known text, image or file output |
| openai-agents | `agents/mcp/util.py` 1169 to 1172 | zero MCP blocks become an empty Python list, which then goes through `str()` |
| pydantic-ai | `messages.py` 2735 and 2838 | an empty list becomes `None`, and `None` becomes `''` |
| pydantic-ai | `models/anthropic/__init__.py` 3759 | `content=tool_result_content or ''` |

The `str()` fallback in LangChain is all or nothing. `json.dumps` can't encode a `datetime`, so it raises, and then the entire object goes through `str()`, including the fields that were fine.

## Is anyone fixing it?

State of the issues on 25 December 2026:

- [LangChain #41761](https://github.com/langchain-ai/langchain/issues/41761), Pydantic model arrives as repr: open. [One fix](https://github.com/langchain-ai/langchain/pull/41774) was closed without merging.
- [LangChain #30578](https://github.com/langchain-ai/langchain/issues/30578), empty list: closed in August. The reason is fair: `[]` can mean "no results" or "no content blocks", and LangChain can't tell which. Their advice is to stringify inside the tool.
- [Pydantic AI #8294](https://github.com/pydantic/pydantic-ai/issues/8294), empty list: open. The reporter saw the model decide its own filter was broken and spend an extra request checking it.
- [MCP #3305](https://github.com/modelcontextprotocol/python-sdk/issues/3305), empty list: [fixed on 14 December](https://github.com/modelcontextprotocol/python-sdk/pull/4086) for typed tools. It shipped in 2.4.0. Before that, expect no text there either.
- [MCP #4224](https://github.com/modelcontextprotocol/python-sdk/issues/4224), `None` dropped from lists: opened on the day I wrote this.
- [OpenAI Agents #1847](https://github.com/openai/openai-agents-python/issues/1847), JSON for tool outputs in realtime sessions: [fixed in March](https://github.com/openai/openai-agents-python/pull/2608). A maintainer said in the issue that it shouldn't be realtime only, but the normal `Runner` still uses `str()`, as the table shows.

I also checked the main branches of LangChain, OpenAI Agents and Pydantic AI today. The lines that cause this are still there.

## The fix: return a string you made yourself

A string passes through all of these untouched. If your data is Pydantic models, dates and Decimals, one line does it:

```python the short fix
from pydantic_core import to_json

return to_json(rows).decode()    # and change the annotation to -> str
```

Don't reach for `json.dumps(rows, default=str)`. It gives you valid JSON with repr hidden inside: my test model came out as `{"order": "id=7 due=datetime.datetime(2026, 12, 25, 9, 30)"}`.

The short fix still sends a bare `[]` for no results, and it can raise on odd data. So I wrote [safe_tool_result.py](/notes/safe_tool_result.py), one file, standard library only:

```python how to use it
from safe_tool_result import safe_result

@tool
def find_orders(customer: str) -> str:
    return safe_result(db.find(customer), empty="No orders for this customer.")
```

Running the file prints this:

```text python safe_tool_result.py
datetime + Decimal  {"due": "2026-12-25T09:30:00", "amt": "10.50"}
None                {"result": null, "message": "The tool finished and returned no value."}
empty list          {"result": [], "count": 0, "message": "The tool finished and found 0 results."}
empty string        {"result": "", "count": 0, "message": "The tool finished and found 0 results."}
NaN                 {"score": "NaN"}
set                 {"tags": ["a", "b"]}
bytes               {"pdf": "(1024 bytes of binary data)"}
circular            {"id": 7, "self": "(circular reference)"}
non-ASCII           {"city": "दिल्ली"}
JSON text           {"id": 7}
plain text          "Order 7 is open."
100,000 rows        Cut to fit: the first 639 results of 100000. Narrow the search for the rest.
```

A long list is cut on whole rows, and the model is told how many there were. Anything else that's too big, like a dict wrapped around a list, is cut wherever the limit falls and marked as cut. So pass the list itself. The default limit is 20,000 characters, change it with `max_chars` (500 is the lowest it goes). I sent all 13 return values from the script below through 11 setups with the helper on. The model got valid JSON, unchanged, in all 143 runs. Then I threw 55 nastier values at it, like endless generators, a list nested 100,000 deep and a 15-million-character string, each at three size limits. It always returned valid JSON within the limit.

Two traps:

- **Change the return annotation to `str`.** I left `list[Order]` on an MCP tool that returned the helper's string, and the model got `Error executing tool lookup`.
- **It can't read your ORM objects.** A plain Python object becomes `(Order object)`. Pick the fields yourself first. You should anyway, or you'll send the model columns it has no business seeing.

In OpenAI Agents, `@function_tool(output_type=Order)` also gave me proper JSON for a model and a dataclass. It refused `list[Order]` and a plain `dict`, because it needs a strict object schema.

## What about NaN, sets, bytes and loops?

Without the helper, on the OpenAI routes and the MCP server:

^ Odd values with no helper
| Value in a dict | LangChain | MCP server | OpenAI Agents | Pydantic AI |
|---|---|---|---|---|
| NaN | `{"score": NaN}`, not valid JSON | `{"score":NaN}`, not valid JSON | `{'score': nan}` | `{"score":null}` |
| set | Python repr | JSON array | Python repr | JSON array |
| bytes that aren't UTF-8 | Python repr | `Error executing tool lookup` | Python repr | base64 |
| circular reference | `{'id': 7, 'self': {...}}` | `Error executing tool lookup` | `{'id': 7, 'self': {...}}` | run crashed, RecursionError |

If your tools raise instead of return, that's a different mess: [what the model sees when a tool throws](/notes/agent-tool-raises-exception-crash-or-message).

## And in Node?

I ran the official `openai` package's `runTools` (6.49.0) the same way. Dates come out as ISO strings, `null` as `null`, `[]` as `[]`. But a `Map` or a `Set` arrives as `{}`, so the data is gone. A tool that returns nothing sends the word `undefined`. A `BigInt` or a circular object throws.

## Check your own versions

[tool_return_table.py](/notes/tool_return_table.py) runs the return values behind the first two tables against whatever you have installed. No API key, the LLM is a dummy on 127.0.0.1, and it skips frameworks it can't find. The MCP part needs `mcp` 2.x. Run it with the Python of your project:

```text python tool_return_table.py "openai-agents, resp"
== openai-agents, responses (openai-agents 0.30.0)
  plain dict       python    {'id': 7, 'ok': True, 'note': None}
  dict + datetime  python    {'id': 7, 'ok': True, 'due': datetime.datetime(2026, 12, 25, 9, 30)}
  dict + Decimal   python    {'id': 7, 'ok': True, 'amt': Decimal('10.50')}
  Pydantic model   python    id=7 due=datetime.datetime(2026, 12, 25, 9, 30)
  list of models   python    [Order(id=7, due=datetime.datetime(2026, 12, 25, 9, 30)), Order(id=8, due=datetime.datetime(2026, 12, 25, 9, 30))]
  dataclass        python    Row(id=7, ok=True)
  enum             python    Status.OPEN
  datetime         python    2026-12-25 09:30:00
  non-ASCII dict   python    {'city': 'दिल्ली', 'name': 'Zoë'}
  list of strings  python    ['red', 'blue']
  None             python    None
  empty list       json      []
  empty string     EMPTY     ""
```

`python` means the text is exactly `str(value)`. `EMPTY` means there was no text.

## What I didn't measure

I didn't test whether a real model answers worse because of any of this. A good model can probably read `Decimal('10.50')`. I found no paper comparing Python repr with JSON in tool results. The Pydantic AI report above is one person's observation. I'd still fix it, because the text changes silently when a column is added, and an empty result with no text leaves the model guessing.

I also didn't send any of this to a real API, so I can't tell you whether a provider accepts `"content": []`. One version of each package, default settings, no streaming.

## Quick answers

### Why does my LangChain tool return a Python repr instead of JSON?

Because something in the result can't be encoded by `json.dumps`: a datetime, Decimal, Pydantic model, dataclass, plain `Enum`, set or bytes. LangChain then falls back to `str()` for the whole result. Return a JSON string from the tool instead.

### Does the OpenAI Agents SDK convert tool output to JSON?

Not by default in 0.30.0. A dict is sent as `str(dict)`, with single quotes, `True` and `None`. Return a JSON string, or set `output_type` if the result is a Pydantic model or dataclass.

### What should a tool return when there are no results?

Text that says so, like `{"result": [], "count": 0, "message": "No orders for this customer."}`. An empty list or `None` can reach the model as an empty string or no content.

## Sources

- [LangChain issue 41761: Pydantic model yields a Python repr](https://github.com/langchain-ai/langchain/issues/41761)
- [LangChain issue 30578: tools that return a list](https://github.com/langchain-ai/langchain/issues/30578)
- [Pydantic AI issue 8294: empty list reaches the model as an empty string](https://github.com/pydantic/pydantic-ai/issues/8294)
- [Pydantic AI docs: advanced tool features](https://pydantic.dev/docs/ai/tools-toolsets/tools-advanced/)
- [MCP Python SDK issue 3305: empty list gives zero content blocks](https://github.com/modelcontextprotocol/python-sdk/issues/3305)
- [MCP Python SDK pull request 4086: send a [] text block](https://github.com/modelcontextprotocol/python-sdk/pull/4086)
- [MCP Python SDK issue 4224: None items dropped from content](https://github.com/modelcontextprotocol/python-sdk/issues/4224)
- [MCP Python SDK docs: structured output](https://github.com/modelcontextprotocol/python-sdk/blob/main/docs/servers/structured-output.md)
- [OpenAI Agents SDK issue 1847: JSON for tool outputs in RealtimeSession](https://github.com/openai/openai-agents-python/issues/1847)
- [OpenAI Agents SDK pull request 2608: realtime tool outputs as JSON](https://github.com/openai/openai-agents-python/pull/2608)
