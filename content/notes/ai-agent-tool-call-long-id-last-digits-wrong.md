---
name: Where long IDs lose their last digits
kind: Debugging
short: I sent a 19-digit ID through eleven Python and Node agent SDKs and a pile of JSON parsers. Every Python SDK kept it. JavaScript and protobuf didn't, and nothing raised an error.
metaTitle: AI Agent Changes the Last Digits of a Long ID: Why and Fix
metaDesc: A 19-digit ID sent through Python and Node agent SDKs, MCP, protobuf and JSON repair. Which step rounds it, how to tell, and a scanner for your tools.
h1: Why your AI agent changes the last digits of a long ID
published: 2026-12-25
updated: 2026-12-25
order: 54
group: Engineering
services: llm-application-development, ai-automation
related: json-repair-truncated-output-wrong-values, pydantic-field-constraints-structured-output-by-sdk, mcp-tool-result-too-large-1048576-byte-limit, ai-phone-agent-last-four-digits-identify-caller, mcp-input-should-be-a-valid-list-json-string
---

If the last digits of a long ID turn into zeros, a parser probably did it. JavaScript and protobuf's `Struct` store JSON numbers as doubles, which are only exact up to 9,007,199,254,740,991 (2^53 - 1). Above that, `1915883588174806058` quietly becomes `1915883588174806000`. Every Python SDK I tested kept it exact. The fix is to make IDs strings, in the tool's schema and in its results.

## Read the wrong ID first

The wrong value often tells you who broke it. For the real ID `1915883588174806058`:

^ What the damaged ID looks like, and where I'd look
| You see | Look at |
|---|---|
| `1915883588174806000` | JavaScript: `JSON.parse`, or anything built on it. jq 1.7.1 does the same once you calculate with the number |
| `1915883588174806016` | A double turned back into an integer in Python |
| `1.915883588174806e+18` | Still a double. protobuf `Struct`, or a Python `float` |
| `1915883588174800000` | Excel, which [keeps 15 digits](https://support.microsoft.com/topic/1bf7b935-36e1-4985-842f-5dfa51f85fe7) (documented, I didn't run it) |
| `71234` where it was `00071234` | A tool argument declared as an integer |
| A digit swapped or missing in the middle | Probably the model. That's an inference, none of my parsers did this |

`...000` and `...016` are the same double. JavaScript prints the shortest number that leads back to it, Python's `int()` prints all of it.

I also put 100,000 random IDs of each length through Node. At 19 digits (up to 2^63) 99.8% changed, by as much as 1,023, and every changed one ended in `00`. At 16 digits, just above 2^53, only half changed, and by 1. So a test with one ID can pass by luck. And 1,000 IDs in a row, starting at this one, came out as 5 different values. If yours are handed out in order, the rounded one can be somebody else's record.

## Every hop, tested

A fake model on my laptop writes the tool call byte for byte, the tool notes what it got and returns a long integer, and I read the digits in the SDK's next request. LiveKit and MCP have no model request in this test, so there I called the tool through the library and read its result. In the two Node rows the tool hands back the number it got. No real model ran. The long ID is the one from the Claude Code bug report further down, the rest is made up.

^ Agent SDKs, default settings. Long number means 1915883588174806058 without quotes
| SDK | Long number to an integer tool | Integer result back to the model | "00071234" to an integer tool | Long number to a string tool |
|---|---|---|---|---|
| Anthropic Python 2.25.0 | exact | exact | **71234** | error |
| Google Gen AI Python 3.12.0 | exact, but see below | exact | error | error |
| Instructor 1.18.0 | exact | not tested | error | error |
| LangChain 1.7.1 | exact | exact | **71234** | error |
| LiteLLM 1.115.0, own loop | exact | exact | exact | exact |
| LiveKit Agents Node 1.12.1, `z.number()` | **rounded** | **rounded** | error | error |
| LiveKit Agents Python 1.9.7 | exact | exact | **71234** | error |
| MCP Python 2.4.1, both ends | exact | exact | **71234** | error |
| OpenAI Agents Python 0.30.0 | exact | exact | **71234** | error |
| OpenAI Node 6.49.0, `runTools` with `parse: JSON.parse` | **rounded** | **rounded** | exact | rounded |
| Pydantic AI 2.84.0 | exact | exact | **71234** | error |

"Error" is the good outcome: the tool doesn't run. Apart from Instructor with its retries off, which raises, the model gets told and can try again. LiteLLM and OpenAI Node don't check arguments against the schema in this setup. OpenAI Node's rounding comes from the `JSON.parse` you give it. Leave `parse` out and your tool gets the raw text, every digit intact. I also streamed the Anthropic, LangChain and OpenAI Agents calls with the ID cut in half, and it survived.

`9007199254740993`, which is 2^53 + 1, gave the same picture everywhere. It's just off by 1.

^ Parsers and converters on their own, given an unquoted number
| Step | 1915883588174806058 | 00071234 |
|---|---|---|
| `@bufbuild/protobuf` 1.10.1, `Struct` | **rounded** | error |
| `destr` 2.0.5 | **rounded** | returns the text unparsed |
| `jiter` 0.18.0 and 0.21.0 | exact | error |
| `jq .` 1.7.1 | exact | **71234** |
| `jq '.id + 0'` 1.7.1 | **rounded** | **71234** |
| `json.loads`, Python | exact | error |
| `JSON.parse`, Node 24.15 | **rounded** | error |
| `json_repair` 0.63.5, Python | exact | **71234** |
| `jsonrepair` 3.15.0, then `JSON.parse` | **rounded** | exact, as a string |
| LangGraph checkpoint 4.4.2 | exact | not tested |
| numpy 2.5.5, one missing value in the array | **rounded** | not tested |
| `partial-json` 0.1.7, Node | **rounded** | **the field is gone** |
| `partial_json_parser` 0.2.1, Python | exact | error |
| protobuf 7.37.1 `Struct`, Python | **rounded** | error |
| PyYAML 6.0.5 | exact | **29340**, read as octal |
| `secure-json-parse` 2.7.0 | **rounded** | error |

Both sides follow the rules. [RFC 8259](https://www.rfc-editor.org/rfc/rfc8259#section-6) only promises that parsers agree on integers up to 2^53 - 1.

## Three places it hits agents

**Gemini function calls.** The API defines a call's `args` and a tool's `response` [as a protobuf `Struct`](https://github.com/googleapis/googleapis/blob/master/google/ai/generativelanguage/v1beta/content.proto), and a `Struct` number [is a double](https://github.com/protocolbuffers/protobuf/blob/main/src/google/protobuf/struct.proto). In [ADK issue 3592](https://github.com/google/adk-python/issues/3592), a project collaborator's plain curl request to `gemini-2.5-flash` on Vertex AI, [same `Struct` there](https://github.com/googleapis/googleapis/blob/master/google/cloud/aiplatform/v1/tool.proto), came back with `1e+16` for `10000000000000001` in November 2025. So it's gone before any SDK sees it. When I sent that float form, Google's SDK turned it into a clean-looking integer, `1915883588174806016`, and called my tool. The issue was closed on 13 October 2026 with "declare the tool parameter as `str`". An [earlier pull request](https://github.com/google/adk-python/pull/3594) that would have done it for you was closed without merging. Results sent to Gemini use the same type, so I'd expect the same loss there, but I couldn't test Google's side.

**MCP clients written in JavaScript.** The TypeScript SDK reads messages with plain `JSON.parse`. [Issue 3150](https://github.com/modelcontextprotocol/typescript-sdk/issues/3150) is open, and the code on `main` still did it when I read it on 25 December. Claude Code has [its own open issue](https://github.com/anthropics/claude-code/issues/78762), which collaborators reproduced on 2.1.233 and 2.1.237. I didn't rerun it, and I found no changelog entry that says it's fixed. The [Go SDK had it too](https://github.com/modelcontextprotocol/go-sdk/issues/1236) and fixed it in September.

There's a twist in that Claude Code thread: a result with only text survives, and one with `structuredContent` doesn't. Digits inside a text block are just characters. With the MCP Python SDK 2.4.1, your return type decides which one you send:

^ The same Python tool returning the same integer ID
| Return type | Sends structuredContent | After JSON.parse |
|---|---|---|
| none, or `dict` | no | exact, it's text |
| `int`, `dict[str, int]`, `dict[str, Any]`, a Pydantic model | yes | text exact, **structuredContent rounded** |
| a Pydantic model with the ID as `str` | yes | exact |

So adding a type hint can break your IDs.

**Your own Node code.** The API response is rounded the moment you call `await res.json()`, before the agent is involved.

## What the model can get wrong

Strings stop the rounding. They don't make a model copy 19 digits correctly. I ran no model, so here's somebody else's number: [BoundaryML](https://boundaryml.com/blog/uuid-swap) had Claude Haiku add up 200 items by ID in October 2025. With raw UUIDs it made 29 and 68 errors in two runs, with small integers 7 and 5. Those are UUIDs, one model and two runs, so take the direction and not the size.

To tell the two apart, log the raw arguments before anything parses them. If the digits are right there and wrong in your tool, it's a parser. For anything that writes or pays, also refuse an ID that never showed up in a tool result or a user message.

## The fix

```python IDs as strings, both ways
from typing import Annotated
from mcp.server.mcpserver import MCPServer
from pydantic import Field

server = MCPServer("shop")
OrderId = Annotated[str, Field(pattern=r"^[0-9]{1,20}$", description="Order ID, digits in quotes. Copy every digit.")]

@server.tool()
def next_order(order_id: OrderId) -> dict[str, str]:
    """The order that comes after this one."""
    row = {"id": 1915883588174806058}      # what your database gives you
    return {"next_id": str(row["id"])}
```

I ran this one. Long IDs and leading zeros come through, and an unquoted number gets an error.

1. **Declare every ID as a string in the schema.** Convert to an integer inside the tool, right before the database call.
2. **Return IDs as strings too.** Convert all of them, or the field changes type depending on the row. Discord [always returns its IDs as strings](https://docs.discord.com/developers/reference#snowflakes) for this reason.
3. **In Zod 4, never use a bare `z.number()` for an ID.** `z.number().int()` at least fails loudly above 2^53. `z.string()` is the one that works.
4. **If an API gives your Node code long numbers,** read them from the source text:

```js needs a runtime with context.source, I ran it on Node 24.15
const keepDigits = (key, value, context) =>
  typeof value === 'number' && Number.isInteger(value) && !Number.isSafeInteger(value) &&
  /^-?\d+$/.test(context?.source ?? '') ? context.source : value

const data = JSON.parse(await res.text(), keepDigits)   // long integers arrive as strings
```

The third argument is [the source text of the value](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/JSON/parse). On an older runtime it's missing, and this quietly gives you the rounded number again. Test it with one long ID.

## Scan your tools

[tool-id-scan.py](/notes/tool-id-scan.py) reads tool lists in OpenAI, Anthropic, Gemini or MCP format, plus saved results. Two small made-up files:

```text python tool-id-scan.py order-tool.json order-result.json
SCHEMA   order-tool.json $.tools[0].input_schema.properties.order_id: declared as integer. Make it a string
IN TEXT  order-result.json $.content[0].text (text).next_id: 1915883588174806058, JavaScript prints 1915883588174806000
NUMBER   order-result.json $.structuredContent.next_id: 1915883588174806058, JavaScript prints 1915883588174806000
3 found
```

It left `quantity` alone, and a long `customer_id` in quotes. The [tests](/notes/tool-id-scan-tests.py) have 25 things it must find and 17 lookalikes it must ignore, like `width`, `page_number` and an integer with a safe maximum. It exits with 1 when it finds something, so you can put it in CI. Files over 5 MB get refused, and a scan that had to stop early never exits with 0.

It guesses IDs by field name. It'll flag an `order_id` that never gets past 5,000, and it can't know that `ref` is a long ID unless your sample has one. Feed it real results, not only schemas.

## What I didn't check

- No real model and no real Gemini, OpenAI or Anthropic endpoint. The Gemini rounding is from Google's issue and API definition.
- I didn't run the MCP TypeScript SDK or Claude Code. I read the SDK's source and put a real Python MCP server's output through the same `JSON.parse`.
- pandas wasn't installed. The numpy row shows the mechanism, an array that turns into floats because one value is missing.
- Only two Node agent SDKs, and nothing from Vercel or LangChain's JavaScript side.
- One version of each package. Rerun it on yours: [long-id-hops.py](/notes/long-id-hops.py) for Python, [long-id-hops.mjs](/notes/long-id-hops.mjs) for Node. They skip what you don't have.

## Quick answers

### Do 10-digit phone numbers or order numbers have this problem?

Not the rounding. Every integer up to 9,007,199,254,740,991 is exact, so anything with 15 digits or fewer is safe. Leading zeros still disappear when the field is an integer, so phone numbers should be strings anyway.

### Can I tell the model in the prompt to copy the ID exactly?

It won't help with rounding. The parser changes the number after the model has written it, or before the model gets to see it.

### Can I get the lost digits back?

Not from the rounded number. At 19 digits, roughly 128 to 1,024 different IDs end up as the same double. Go back to the raw response, or look the record up by something else.

## Sources

- [RFC 8259, section 6: numbers in JSON](https://www.rfc-editor.org/rfc/rfc8259#section-6)
- [protobuf struct.proto: number_value is a double](https://github.com/protocolbuffers/protobuf/blob/main/src/google/protobuf/struct.proto)
- [Gemini API definition: FunctionCall and FunctionResponse](https://github.com/googleapis/googleapis/blob/master/google/ai/generativelanguage/v1beta/content.proto)
- [Vertex AI API definition: FunctionCall and FunctionResponse](https://github.com/googleapis/googleapis/blob/master/google/cloud/aiplatform/v1/tool.proto)
- [Google ADK issue 3592: big integer precision loss in tool calling](https://github.com/google/adk-python/issues/3592)
- [Google ADK pull request 3594, closed without merging](https://github.com/google/adk-python/pull/3594)
- [MCP TypeScript SDK issue 3150: client rounds large integers](https://github.com/modelcontextprotocol/typescript-sdk/issues/3150)
- [Claude Code issue 78762: MCP client loses precision above 2^53](https://github.com/anthropics/claude-code/issues/78762)
- [MCP Go SDK issue 1236: structuredContent loses precision](https://github.com/modelcontextprotocol/go-sdk/issues/1236)
- [MDN: JSON.parse and context.source](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/JSON/parse)
- [Discord developer docs: snowflakes](https://docs.discord.com/developers/reference#snowflakes)
- [Microsoft: last digits change to zeros in Excel](https://support.microsoft.com/topic/1bf7b935-36e1-4985-842f-5dfa51f85fe7)
- [BoundaryML: UUID swapping, October 2025](https://boundaryml.com/blog/uuid-swap)
