---
name: When a tool argument arrives as a JSON string
kind: Debugging
short: The model sent a list, your tool got the text of a list. I sent the same bad arguments to nine Python and three Node setups. One repairs them, and that repair has traps of its own.
metaTitle: MCP "Input should be a valid list": Why, and the Fix
metaDesc: The model sent a list but your tool got a JSON string. What nine Python and three Node setups do with it, which client bugs are fixed, and a safe repair.
h1: "Input should be a valid list", but the model did send a list
published: 2026-12-25
updated: 2026-12-25
order: 61
group: Engineering
services: llm-application-development, ai-automation
related: agent-tool-raises-exception-crash-or-message, mcp-tool-timeout, ai-agent-tool-call-long-id-last-digits-wrong, ai-agent-overwrites-fields-with-null-strict-mode-optional-arguments, tool-docstring-args-description-sent-to-model-by-framework
---

The list arrived as text: `"[\"red\", \"blue\"]"` instead of `["red", "blue"]`. Look for `input_type=str` in the error (the MCP Python SDK hides it since 2.4.0). A common trigger is a parameter whose schema has no type, or lost it on the way to the model. So give every parameter a type and update the client: Claude Code repairs most of these since 2.1.246. If you can't, parse the text before validation, but only where the schema doesn't allow a string.

## What each library does with it

A fake model on my laptop made the same call everywhere, with default settings. LiveKit and MCP got it straight from my script. The tool, the colours and the address are made up. In the two "read" rows I read the source and ran nothing.

^ The argument arrives as text. Versions as installed or read on 25 December 2026
| Library | List, dict or model | The same, one level down | "3" for int, "false" for bool | "null" for int or None | List text, parameter is str or list |
|---|---|---|---|---|---|
| Anthropic SDK 2.25.0, tool runner | clear error | clear error | converted | clear error | stays text |
| FastMCP 4.2.11 (read) | clear error | not checked | converted | not checked | not checked |
| Google Gen AI SDK 3.12.0 | **vague error**, for a model **error that hides the type** | mixed | **error that hides the type** | **error that hides the type** | stays text |
| Instructor 1.18.0 | clear error | clear error | clear error | clear error | stays text |
| LangChain 1.7.1 | clear error | clear error | converted | clear error | stays text |
| LiteLLM 1.115.0, own loop | **wrong value** | **wrong value** | **wrong value** | **wrong value** | stays text |
| LiveKit Agents 1.9.7, Python | clear error | clear error | converted | clear error | stays text |
| LiveKit Agents 1.12.1, Node | clear error | clear error | clear error | clear error | stays text |
| MCP Python SDK 2.4.1 | **repaired** | clear error | converted | **repaired** | **becomes a list** |
| MCP TypeScript SDK 1.32.3, 2.6.0 (read) | clear error | not checked | clear error | not checked | not checked |
| OpenAI Agents SDK 0.30.0 | **vague error** | **vague error** | converted | **vague error** | stays text |
| OpenAI Node 6.49.0, `JSON.parse` | **wrong value** | **wrong value** | **wrong value** | **wrong value** | stays text |
| OpenAI Node 6.49.0, `zodFunction` | clear error | clear error | clear error | clear error | stays text |
| Pydantic AI 2.84.0 | clear error | clear error | converted | clear error | stays text |

- **Clear error** means the text names the argument and says what it should be.
- **Wrong value** means nobody checked, and the tool ran with the text. A Python loop over it gives you `[`, `"`, `r`, `e`, `d`.
- **One level down** is a list inside a model, or a model inside a list. The MCP Python SDK only repairs the top level.
- `zodFunction` refused my dict parameter before any call, so that row covers lists and objects.

JSON encoded twice and Python quotes (`['red', 'blue']`) got repaired by nobody. Plain `red` for a list was never turned into a list either.

Run it on your versions: [stringified-args.py](/notes/stringified-args.py) and [stringified-args.mjs](/notes/stringified-args.mjs). No API key, and they skip what you don't have.

## The text the model gets

```text a list arrived as text, the parameter is called value
Anthropic       ValueError('Invalid arguments for function save: value: Input should be a valid list')
Google          {"error": "isinstance() argument 2 cannot be a parameterized generic"}
LangChain       Error invoking tool 'save' with kwargs {'name': 'x', 'value': '["red", "blue"]'} with error:
                 value: Input should be a valid list
                 Please fix the error and try again.
OpenAI Agents   An error occurred while running the tool.
Pydantic AI     {"error":[{"type":"list_type","loc":["value"],"msg":"Input should be a valid array","input":"[\"red\", \"blue\"]"}]}
LiveKit Node    Arguments parsing failed: [{"expected": "array", ..., "message": "Invalid input: expected array, received string"}]
```

(I shortened the LiveKit one.) Google's is a Python error from inside the SDK. For a number it says `function call argument value 3 is not compatible with parameter annotation <class 'int'>`, without mentioning that the 3 was text.

I ran no real model, so I can't tell you how often one recovers from each. What else can go wrong in a tool call, and what the model reads then, is in [the note on tool errors](/notes/agent-tool-raises-exception-crash-or-message).

## Why a list turns into text

**The model never saw a type.** On 18 October, a collaborator [closed the biggest Claude Code report](https://github.com/anthropics/claude-code/issues/25865) and named two bugs. In Cowork, parameters declared with `oneOf`, `anyOf` or `$ref` "reached the model without their type". In Claude Code, the model "could emit a string for any parameter whose schema arrived without a type". So your server can be fine and still get text.

Check your own schemas first:

```python parameters without a type, for an MCP Python server
for tool in await server.list_tools():
    for name, p in tool.input_schema.get("properties", {}).items():
        if not p.keys() & {"type", "anyOf", "oneOf", "allOf", "$ref", "enum", "const"}:
            print(f"{tool.name}.{name} has no type")
```

In the MCP Python SDK 2.4.1, `Any` publishes an empty schema. Leaving out the type hint publishes `"type": "string"`, so you're asking for text. If JSON text comes, it still gets parsed, like for `Any`.

**The model does it anyway.** An [open LangChain issue](https://github.com/langchain-ai/langchain-google/issues/1819) says Gemini models send properly typed list arguments as JSON strings. No MCP involved. I haven't reproduced it.

^ Client reports, state on 25 December 2026
| Report | State |
|---|---|
| [Claude Code 25865](https://github.com/anthropics/claude-code/issues/25865), objects as strings | Closed as fixed: Claude Desktop 1.1.4498, Claude Code 2.1.246. "A few less common schema shapes" still aren't repaired |
| [Claude Code 26094](https://github.com/anthropics/claude-code/issues/26094), the same in Cowork | Closed as a duplicate of 25865 |
| [Claude Code 82652](https://github.com/anthropics/claude-code/issues/82652), empty schema | Closed, fixed in 2.1.246 |
| [Claude Code 18260](https://github.com/anthropics/claude-code/issues/18260), `$ref` | Closed, fixed in 2.1.131 |
| [Claude Code 86459](https://github.com/anthropics/claude-code/issues/86459), lists, on and off | Closed by the stale bot. The parameter was `{}`, so it looks like 82652 to me |
| [Claude Code 95239](https://github.com/anthropics/claude-code/issues/95239), null as text | Open. A commenter still got the text `"null"` for an untyped field on 2.1.346 |
| [Cursor forum 145807](https://forum.cursor.com/t/145807) and [151602](https://forum.cursor.com/t/151602) | Closed automatically, no fix named in the thread. Suggested workaround: pick a model instead of auto |
| [Dify 30973](https://github.com/langgenius/dify/issues/30973), Python quotes | Closed as not planned. A contributor couldn't reproduce it |
| [n8n 33864](https://github.com/n8n-io/n8n/issues/33864) | Open. n8n measured full schemas in 200 calls and thinks the client loses the type |

## The quiet traps

### The MCP Python SDK also "repairs" text you meant

[Its repair](https://github.com/modelcontextprotocol/python-sdk/blob/v2.4.1/src/mcp/server/mcpserver/utilities/func_metadata.py#L279) skips parameters that are plain text, like `str` or `str | None`. For `str | list`, `str | dict` or `Any` it parses first:

^ MCP Python SDK 2.4.1, the text sent was what the caller meant
| Parameter | Text sent | Tool gets |
|---|---|---|
| `str` or `dict` | `{"a": 1}` | a dict |
| `str` or `dict` | `{"a": 1.0, "a": 2, "big": 1e999}` | `{'a': 2, 'big': inf}` |
| `str` or `dict` | `["x"]` | an error: `Input should be a valid string` |
| `Any` | `null` | `None` |
| `Any` | `8` | the text `8` |

The third one is this article's error backwards: the model sent a string and gets told to send a string. If a tool writes files, declare the content as `str` and nothing else. In 1.30.0 the check was [only for exactly `str`](https://github.com/modelcontextprotocol/python-sdk/blob/v1.30.0/src/mcp/server/fastmcp/utilities/func_metadata.py#L179), so by my reading `str | None` had the problem too.

### FastMCP isn't the MCP Python SDK

The standalone FastMCP rejects a JSON string for a model, and says so in [its docs](https://github.com/PrefectHQ/fastmcp/blob/v4.2.11/docs/servers/tools.mdx) and [a test](https://github.com/PrefectHQ/fastmcp/blob/v4.2.11/tests/server/test_input_validation.py#L174). Switch from one to the other and calls that worked can start to fail.

### z.coerce.boolean() turns "false" into true

Same for `"0"` and `"null"`. `z.coerce.number()` makes `""` a 0. I ran both on zod 4.6.7. `z.stringbool()` reads `"false"` correctly.

## The fix

1. **Give the parameter a real type.** `list[str]`, not `Any` and not a bare name.
2. **Turn on strict mode if you call the model yourself.** [Anthropic](https://platform.claude.com/docs/en/agents-and-tools/tool-use/strict-tool-use) and [OpenAI](https://developers.openai.com/api/docs/guides/function-calling) both document that arguments then follow the schema. As an MCP server you don't control that.
3. **Repair what's left, before validation.**

Don't widen the type to `list[str] | str`, even if the error goes away. It tells the model that text is fine, and then nothing can tell a broken list from a real string.

### One parameter

```python Pydantic
import json
from typing import Annotated
from pydantic import BeforeValidator

def from_text(v):
    if isinstance(v, str) and v.lstrip()[:1] in ("[", "{"):
        try:
            return json.loads(v)
        except ValueError:
            pass
    return v

Tags = Annotated[list[str], BeforeValidator(from_text)]
```

```js zod 4
const fromText = schema => z.preprocess(v => {
  if (typeof v !== 'string' || !/^\s*[[{]/.test(v)) return v
  try { return JSON.parse(v) } catch { return v }
}, schema)
```

The published schema stays an array in both. I ran the Python one in all nine Python setups. It works everywhere except in LiteLLM, where nothing validates, and **Google, where it breaks real lists too**.

### Every tool at once

[unstringify.py](/notes/unstringify.py) works from the tool's JSON schema. Standard library only.

```python one line for an MCP server
from unstringify import mcp_middleware

server.middleware.append(mcp_middleware(server))
```

Repairs get logged to stderr, because an MCP server on stdio needs stdout for the protocol. It also has hooks for LangChain, OpenAI Agents and Pydantic AI. In your own loop, call it directly:

```python before you run the tool
args, repaired = unstringify({"tags": '["red", "blue"]', "note": '["keep me"]'}, schema)
# {'tags': ['red', 'blue'], 'note': '["keep me"]'}
# [('$.tags', 'array')]
```

It replaces a text only if all three are true:

- The schema can't accept a string there. No type means hands off.
- The whole text is valid JSON, encoded once or twice. No Python quotes, no cut-off lists, no duplicate keys, no `1e999`.
- The result has a type the schema asks for.

It follows `$ref` and unions and goes into nested objects. If two object shapes are possible, it doesn't go inside. [The tests](/notes/unstringify-tests.py) have 26 texts it must repair and 45 lookalikes it must leave alone, like `"null"` for a `str | None` and `0042` for an integer. They also run the four hooks in the real libraries. I broke the code in 29 ways and the tests went red each time.

The MCP SDK calls its middleware signature provisional, so pin your version. And that hook doesn't switch off the SDK's own repair, so the traps above stay.

## When not to use it

- **The parameter has no type.** Fix the schema. A repair would be guessing.
- **The text isn't valid JSON.** Send the error back. A repair library can [return wrong values](/notes/json-repair-truncated-output-wrong-values) from a cut-off list.
- **A person approves the call.** With MCP the approval happens in the client, before your server repairs anything, so they saw the text version.
- **You see `repaired` in the log all the time.** Then the client or the schema is broken. Fix that and keep the log.

A call that hangs instead of failing is a different bug, see [who times out first](/notes/mcp-tool-timeout). And numbers sent as text are fine for IDs. [Long IDs should be strings](/notes/ai-agent-tool-call-long-id-last-digits-wrong) anyway.

## What I didn't check

- No real model and no real client. The Claude, Cursor, Dify and n8n parts come from their threads.
- FastMCP and the MCP TypeScript SDK aren't installed here. `unstringify` should fit FastMCP's `on_call_tool` middleware, but I haven't run that.
- One version of each library, default settings.

## Quick answers

### What does input_type=str mean in "Input should be a valid list"?

Your tool got a string. If `input_value` starts with `'[`, it's a list that was turned into text. If it's a plain word, the model really sent one value, and the error is right. The MCP Python SDK [hides both since 2.4.0](https://github.com/modelcontextprotocol/python-sdk/blob/v2.4.0/src/mcp/server/mcpserver/utilities/func_metadata.py#L150), so there you have to log the arguments yourself.

### How do I fix "expected array, received string" in an MCP server?

That's zod's wording for the same thing. The TypeScript SDK [validates and doesn't repair](https://github.com/modelcontextprotocol/typescript-sdk/blob/v2.6.0/packages/server/src/server/mcp.ts#L395). Give the parameter a type, update the client, and wrap the schema in `fromText` if it still happens.

### Is it safe to json.loads every string argument?

No. A note, a file or a search text can be valid JSON and still be meant as text. Only parse where the schema rules out a string.

## Sources

- [Claude Code issue 25865: object parameters as strings, with the cause and the fixed versions](https://github.com/anthropics/claude-code/issues/25865)
- [Claude Code issue 82652: empty schema](https://github.com/anthropics/claude-code/issues/82652)
- [Claude Code changelog, 2.1.246](https://github.com/anthropics/claude-code/blob/main/CHANGELOG.md)
- [langchain-google issue 1819: Gemini list and dict arguments as strings](https://github.com/langchain-ai/langchain-google/issues/1819)
- [MCP Python SDK 2.4.1 source: pre_parse_json](https://github.com/modelcontextprotocol/python-sdk/blob/v2.4.1/src/mcp/server/mcpserver/utilities/func_metadata.py#L279)
- [MCP Python SDK 1.30.0 source: pre_parse_json](https://github.com/modelcontextprotocol/python-sdk/blob/v1.30.0/src/mcp/server/fastmcp/utilities/func_metadata.py#L153)
- [FastMCP 4.2.11 source: argument validation](https://github.com/PrefectHQ/fastmcp/blob/v4.2.11/fastmcp_slim/fastmcp/tools/function_tool.py#L178)
- [FastMCP 4.2.11 docs: tools](https://github.com/PrefectHQ/fastmcp/blob/v4.2.11/docs/servers/tools.mdx)
- [MCP TypeScript SDK 1.32.3 source: validateToolInput](https://github.com/modelcontextprotocol/typescript-sdk/blob/1.32.3/src/server/mcp.ts#L316)
- [MCP TypeScript SDK 2.6.0 source: validateToolInput](https://github.com/modelcontextprotocol/typescript-sdk/blob/v2.6.0/packages/server/src/server/mcp.ts#L395)
- [Claude docs: strict tool use](https://platform.claude.com/docs/en/agents-and-tools/tool-use/strict-tool-use)
- [OpenAI docs: function calling, strict mode](https://developers.openai.com/api/docs/guides/function-calling)
