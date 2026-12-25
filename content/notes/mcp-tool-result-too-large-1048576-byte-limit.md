---
name: MCP results and the 1 MiB limit
kind: Debugging
short: Why a 600 KB MCP tool result breaks a 1 MiB limit, why the same tool only fails sometimes, and how to get big results through.
metaTitle: MCP: Server-Sent Event Exceeded the 1048576 Byte Limit
metaDesc: A 600 KB MCP tool result fails because the Python SDK sends it twice. Exact limits per transport, why it only fails sometimes, and the fixes.
h1: "Server-sent event exceeded the 1048576 byte limit" with a 600 KB MCP result
published: 2026-12-25
updated: 2026-12-25
order: 36
group: Engineering
services: llm-application-development, architecture-review
related: mcp-tool-timeout, json-dumps-unicode-tool-result-tokens, llm-stream-cut-off-no-error, agent-tool-raises-exception-crash-or-message, ai-agent-tool-call-long-id-last-digits-wrong, mcp-input-should-be-a-valid-list-json-string, mcp-attempted-to-exit-cancel-scope-different-task, agent-tool-return-value-python-repr-instead-of-json, agent-tool-returns-image-base64-text-or-omitted-by-framework
---

Your text is in that message twice. The MCP Python SDK 2.x puts a tool's string into `content` and again into `structuredContent`, and its client refuses any single SSE event over 1,048,576 bytes. So a default tool fails at 524,217 plain ASCII characters. Set `structured_output=False` on the tool and it gets to 1,048,467. You can also raise the cap in the client with `max_sse_event_size`, but a smaller result is usually the better fix.

## The exact size where it breaks

I ran server and client on my laptop with mcp 2.4.1 and searched for the largest result that still arrives, down to one character.

^ Largest tool result that arrives, in ASCII characters. mcp 2.4.1, httpx2 2.18.2, Python 3.12, default client settings. I stopped at 8 MiB (8,388,608 characters)
| Transport | Default tool | `structured_output=False` |
|---|---|---|
| Streamable HTTP, protocol 2025-11-25 | **524,216** | 1,048,467 |
| Streamable HTTP, protocol 2026-07-28, plain call | 8 MiB still fine | 8 MiB still fine |
| Streamable HTTP, protocol 2026-07-28, tool sent progress first | **524,164** | 1,048,362 |
| Streamable HTTP, server with `json_response=True` | 8 MiB still fine | 8 MiB still fine |
| Old SSE transport | **524,216** | 1,048,467 |
| stdio | 8 MiB still fine | 8 MiB still fine |

The math for the first row: 2 × 524,216 characters plus 144 bytes of JSON and SSE around them is 1,048,576. One more character is over. I also looked at the raw response, and a 1,000 character result is in there two times by default and once with structured output off.

These ASCII numbers aren't new. Somebody [measured the 2025-11-25 and old SSE limits](https://github.com/modelcontextprotocol/python-sdk/issues/3803) in the SDK's issue tracker in November, and mine match to the byte. The two "plain call" and "progress" rows, and the languages below, are what I was missing there.

The duplicate is on purpose. The [spec says](https://modelcontextprotocol.io/specification/2026-07-28/server/tools) a tool with structured content SHOULD also return it as text, for older clients. The SDK [does both](https://github.com/modelcontextprotocol/python-sdk/blob/v2.4.1/src/mcp/server/mcpserver/utilities/func_metadata.py#L277) as soon as your function has a return type like `-> str`.

## Why the same tool only fails sometimes

Look at rows 2 and 3. Same server, same tool, same client. With protocol 2026-07-28, the Python server waits before it picks a response format:

- The tool finishes quickly and sends nothing in between: the answer is plain JSON. The cap is only for SSE events, so it doesn't apply.
- The tool sends a progress message first, or runs longer than [15 seconds](https://github.com/modelcontextprotocol/python-sdk/blob/v2.4.1/src/mcp/server/_streamable_http_modern.py#L146): the answer is an SSE stream, and the cap is back.

I returned the same 600,000 characters after 1 second and after 16:

```text from mcp-result-size.py
600,000 characters, 2026-07-28, no progress
  tool takes 1 s: ok
  tool takes 16 s: SSE stream failed: Server-sent event exceeded the 1048576 byte limit.
```

So this can pass every test on your machine and fail in production on the day the database is slow. The error talks about size, but what changed is the time. The people behind [indico-mcp](https://github.com/cohm/indico-mcp/issues/67) found the same 15 seconds with attachments in December.

Which protocol you get depends on the client. `Client(url)` picked 2026-07-28 with my server. `ClientSession` with `initialize()` got 2025-11-25, and there the default server streams every answer. The TypeScript SDK's server [documents](https://github.com/modelcontextprotocol/typescript-sdk/blob/v2.6.0/packages/server/src/server/createMcpHandler.ts) a similar default: JSON, unless the tool sends a message before its result.

## Hindi, accents and emoji hit it much earlier

The limit counts bytes, after JSON encoding. And the two protocol versions encode differently.

^ Largest result over SSE, in characters of one kind. Same setup as above
| Text is all | 2025-11-25, default | 2025-11-25, text only | 2026-07-28, default | 2026-07-28, text only |
|---|---|---|---|---|
| `x` | 524,216 | 1,048,467 | 524,164 | 1,048,362 |
| `é` | 262,108 | 524,233 | **87,360** | 174,727 |
| `क` | 174,738 | 349,489 | **87,360** | 174,727 |
| 😀 | 131,054 | 262,116 | **43,680** | 87,363 |
| `"` | 262,108 | 524,233 | 262,082 | 524,181 |
| newline | 262,108 | 524,233 | 262,082 | 524,181 |

On 2025-11-25 the server writes real UTF-8, so `क` is 3 bytes. On 2026-07-28 it uses Python's [plain `json.dumps`](https://github.com/modelcontextprotocol/python-sdk/blob/v2.4.1/src/mcp/server/_streamable_http_modern.py#L157), which turns `क` into `\u0915`. That's 6 bytes, sent twice. Real text has spaces, and those stay 1 byte. A normal Hindi sentence, repeated, got to 106,118 characters over SSE before it broke the 1 MiB limit.

This doesn't cost you tokens. The client parses the JSON and gets normal Hindi back. The escapes that do cost tokens are the ones inside your string, and that's [another note](/notes/json-dumps-unicode-tool-result-tokens).

Real results aren't all one character. I made up 500 orders with a short Hindi note each, 70,012 bytes as compact JSON, and returned them in five ways:

^ Bytes on the wire for the same 500 orders, from mcp-result-fixes.py
| Tool returns | 2025-11-25 | 2026-07-28, SSE |
|---|---|---|
| `str`, `json.dumps` with `indent=2` | 190,155 (2.7x) | 268,376 (3.8x) |
| `str`, `json.dumps` | 162,149 (2.3x) | 240,370 (3.4x) |
| `list[dict[str, Any]]` | 159,622 (2.3x) | 237,843 (3.4x) |
| `dict[str, Any]` | 147,162 (2.1x) | 225,383 (3.2x) |
| `dict[str, Any]`, `structured_output=False` | 77,129 (1.1x) | 116,350 (1.7x) |

Every quote in JSON needs a backslash once the JSON sits inside a string. That's why it's more than 2x.

## Which versions have the cap

The cap comes from `httpx2`, the HTTP library under the SDK. It [arrived in httpx2 2.10.0](https://github.com/pydantic/httpx2/releases/tag/v2.10.0) on 9 August 2026, so a server that never finishes an event can't fill your memory.

^ Python SDK as a client. I ran 2.4.1 and read the source for the others
| mcp version | Cap per SSE event | Can you change it? | What the error says |
|---|---|---|---|
| 1.30.0 | None that I found, it uses `httpx-sse` | Nothing to change | |
| 2.0.0, 2.1.1, 2.2.0 | 1 MiB if httpx2 is 2.10.0 or newer | No setting | `SSE stream ended without a response` |
| 2.3.0 | 1 MiB | Streamable HTTP only | Names the limit |
| 2.4.0, 2.4.1 | 1 MiB | Streamable HTTP and old SSE | Names the limit |

Row 2 is nasty. mcp 2.0.0 [only asks for](https://github.com/modelcontextprotocol/python-sdk/blob/v2.0.0/pyproject.toml#L127) `httpx2>=2.5.0`. If your lock file moves httpx2 past 2.10, big results should start failing with the same mcp version and the same code. I didn't run that, it's my reading of the two repos. But the [same issue](https://github.com/modelcontextprotocol/python-sdk/issues/3803) reports the failure on mcp 2.0.0 with httpx2 2.13.0. And the message there doesn't mention size. You get the same words [when a call dies from silence](/notes/mcp-tool-timeout), so check how big the result is before you touch a timeout.

On the old SSE transport the damage is bigger. The event kills the whole session, and your call only says `Connection closed`. The real reason is in the exception you get when the client closes. On Streamable HTTP only that one call fails, and mine kept working on the same connection.

## Fixes, in the order I'd try them

**1. Return less.** Even when half a megabyte arrives, somebody has to put it into a model. A page with a cursor works on every transport:

```python from mcp-result-fixes.py
PAGE = 40_000                               # characters of JSON per page

@app.tool()
def list_orders(cursor: int = 0) -> dict[str, Any]:
    """Orders, one page at a time. Call again with next_cursor until it is null."""
    page, size = [], 0
    for order in ORDERS[cursor:]:
        size += len(json.dumps(order))      # escaped on purpose, that's the worst case on the wire
        if page and size > PAGE:
            break
        page.append(order)
    end = cursor + len(page)
    return {"orders": page, "next_cursor": end if end < len(ORDERS) else None, "total": len(ORDERS)}
```

Cut by size, not by row count, or one customer with long notes breaks it again. A single row bigger than the page still goes out alone. MCP's own pagination is for lists like `tools/list`, so inside a tool result you build the cursor yourself. My 8,000 orders took 45 calls, which also shows when paging is wrong: if the model needs all of it, give it a filter or a total.

**2. Return a link.** When the user wants the file and the model doesn't need to read it, send a [resource link](https://modelcontextprotocol.io/specification/2026-07-28/server/tools#resource-links):

```python from mcp-result-fixes.py
@app.tool()
def export_orders() -> list[TextContent | ResourceLink]:
    """Export all orders as files of 1,000."""
    links = [ResourceLink(type="resource_link", name=f"orders from {n}", uri=f"orders://export/{n}")
             for n in range(0, len(ORDERS), 1000)]
    return [TextContent(type="text", text=f"{len(ORDERS)} orders in {len(links)} files"), *links]

@app.resource("orders://export/{start}", mime_type="application/json")
def orders_file(start: int) -> str:
    return json.dumps(ORDERS[start:start + 1000], ensure_ascii=False)
```

The tool result was 772 bytes. But reading a resource has the same cap. It's only sent once, so on 2025-11-25 my limit was 1,048,447 characters. That's why the export is split. A normal HTTPS download link avoids MCP completely. And check that your client does something with links, because not every client has to follow them.

**3. Send it once.** `@app.tool(structured_output=False)`. This removes `structuredContent` and the output schema, so code that reads `result.structured_content` gets `None`. Clients that only read the text won't notice. In my test a plain `-> dict` was also sent only once, because the SDK [only structures typed dicts](https://github.com/modelcontextprotocol/python-sdk/blob/v2.4.1/src/mcp/server/mcpserver/utilities/func_metadata.py#L362) on its own.

**4. Raise the cap,** if you own the client and trust the server:

```python mcp 2.3.0 or newer
from mcp import Client
from mcp.client.streamable_http import streamable_http_client

big = streamable_http_client(url, max_sse_event_size=16 * 1024 * 1024)   # None removes the cap
async with Client(big) as client:
    ...
```

From 2.4.0 on, `sse_client` takes the same option. In FastMCP it's on [`StreamableHttpTransport`](https://gofastmcp.com/clients/transports).

The OpenAI Agents SDK 0.30.0 [doesn't pass it on](https://github.com/openai/openai-agents-python/blob/v0.30.0/src/agents/mcp/_compat.py#L94), and I found no parameter for it. A subclass got my 600,000 characters through after 16 seconds, where the normal class failed:

```python OpenAI Agents SDK 0.30.0 with mcp 2.4.1
class BigResults(MCPServerStreamableHttp):
    def create_streams(self):
        return streamable_http_client(self.params["url"], max_sse_event_size=16 * 1024 * 1024)
```

This version ignores your `headers`, `auth` and HTTP timeouts. If you use those, pass your own `http_client` as well.

**5. Switch the server to JSON,** with `json_response=True`. No SSE events, no cap. You pay for it: the [docs say](https://github.com/modelcontextprotocol/python-sdk/blob/v2.4.1/docs/run/index.md) progress messages for the call get dropped, and a tool that asks the user something in the middle raises an error. I'd only do this for simple request and answer servers.

## Documented limits per client and transport

Raising the Python cap doesn't raise anybody else's. This is what I found written down.

^ Limits on one tool result unless the row says otherwise. Docs and source read on 25 December 2026. Only the two MCP Python SDK rows were run
| Client or SDK | Where | Limit | What happens above it | Setting |
|---|---|---|---|---|
| AgentCore Gateway | Gateway | [6 MB payload](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/bedrock-agentcore-limits.html) | Not stated there | Adjustable quota |
| Claude Code | HTTP and SSE | [16 MiB](https://code.claude.com/docs/en/mcp) per JSON body or event | The request fails | None listed |
| Claude Code | WebSocket | [16 MiB](https://code.claude.com/docs/en/mcp) per message | Connection closes | None listed |
| Claude Code | Text shown to the model | [50,000 characters or 25,000 tokens](https://code.claude.com/docs/en/mcp) | Saved to a file, Claude gets the path | `anthropic/maxResultSizeChars` on the tool, `MAX_MCP_OUTPUT_TOKENS` |
| claude.ai, Claude Desktop | Tool result | [About 150,000 characters](https://claude.com/docs/connectors/building) | Not stated there | None listed |
| Codex | Text shown to the model | [A token budget](https://learn.chatgpt.com/docs/extend/mcp), no number given | Truncated | `output_token_limit` per tool |
| FastMCP client | Streamable HTTP | [1 MiB](https://gofastmcp.com/clients/transports) per SSE event | Not stated there | `max_sse_event_size` |
| Gemini CLI 0.74.1 | Text shown to the model | [40,000 characters](https://github.com/google-gemini/gemini-cli/blob/v0.74.1/docs/reference/configuration.md) | Truncated | `tools.truncateToolOutputThreshold` |
| MCP Python SDK 2.4.1, client | SSE, both HTTP transports | [1 MiB](https://py.sdk.modelcontextprotocol.io/client/transports/) per event | The call fails, on old SSE the session too | `max_sse_event_size` |
| MCP Python SDK 2.4.1, server | HTTP request, so tool **arguments** | [4 MiB](https://github.com/modelcontextprotocol/python-sdk/blob/v2.4.1/src/mcp/server/transport_security.py#L15) | HTTP 413 | `max_request_body_size` |
| MCP Rust SDK, rmcp 3.17.0 | SSE event, JSON body, stdio line | [16 MiB](https://github.com/modelcontextprotocol/rust-sdk/blob/rmcp-v3.17.0/crates/rmcp/src/transport/common/client_side_sse.rs#L18) each | Error on HTTP, line dropped on stdio | `max_sse_event_size` and others |
| MCP TypeScript SDK 2.6.0 | stdio | [10 MiB](https://github.com/modelcontextprotocol/typescript-sdk/blob/v2.6.0/packages/core-internal/src/shared/stdio.ts#L4) | Error, and the transport closes | `maxBufferSize` |

Some gaps, so nobody reads too much into this. I saw no size cap in the TypeScript SDK's HTTP client code, but I only read it. The MCP pages of Cursor and VS Code don't mention a result limit. That means undocumented, it doesn't mean unlimited.

Two kinds of numbers are mixed in there. The MiB ones decide if the message arrives. The character and token ones decide how much of it the model sees, and they're far smaller. If you're anywhere near 1 MiB, you've already passed most of them.

## Measure your own setup

[mcp-result-size.py](/notes/mcp-result-size.py) runs the first two tables, in a minute or two:

```bash
uv run --python 3.12 --with mcp==2.4.1 mcp-result-size.py
```

With `serve` at the end it becomes a server on `http://127.0.0.1:8765/mcp`, and with `stdio` a stdio one, so you can point another client at it. Ask for the tool `text` with `size=524216`, then `524217`. Add `wait=16` to see the slow case. The tool `text_once` is the same without structured output.

[mcp-result-fixes.py](/notes/mcp-result-fixes.py) has the orders, the paging and the links.

## What I didn't check

- One laptop, loopback, no proxy. A gateway or proxy in the middle can have its own limits.
- Only Python on both ends. A server in another language may send the text once, or encode it differently.
- "8 MiB still fine" means I stopped there. It doesn't mean there's no limit.
- This moves. The cap came in August and the settings for it in October and December. Check your version before you trust my numbers.

## Quick answers

### What is 1048576 bytes in MB?

Exactly 1 MiB, or about 1.05 MB. With the MCP Python SDK's defaults, the text you return only gets about half of that, because it's sent twice.

### Does the MCP spec set a maximum tool result size?

I found none in the tools and Streamable HTTP pages of revision 2026-07-28. The limits come from clients, SDKs and gateways.

### How big can an image or PDF in a tool result be?

Around 786 KB of original file for a default Python client over SSE. Files travel as base64, which adds a third. When I returned an `Image`, it was sent once, without a structured copy.

## Sources

- [Python SDK issue 3803: results over 1 MiB over SSE and Streamable HTTP](https://github.com/modelcontextprotocol/python-sdk/issues/3803)
- [Python SDK pull request 3600: max_sse_event_size for Streamable HTTP](https://github.com/modelcontextprotocol/python-sdk/pull/3600)
- [Python SDK pull request 4051: the same for the old SSE client](https://github.com/modelcontextprotocol/python-sdk/pull/4051)
- [Python SDK docs: client transports](https://py.sdk.modelcontextprotocol.io/client/transports/)
- [httpx2 pull request 1071: max_event_size](https://github.com/pydantic/httpx2/pull/1071)
- [MCP specification 2026-07-28: tools](https://modelcontextprotocol.io/specification/2026-07-28/server/tools)
- [MCP specification 2026-07-28: Streamable HTTP](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http)
- [MCP specification 2026-07-28: pagination](https://modelcontextprotocol.io/specification/2026-07-28/server/utilities/pagination)
- [Claude Code docs: MCP output limits](https://code.claude.com/docs/en/mcp)
- [Claude docs: build an MCP server](https://claude.com/docs/connectors/building)
- [Codex docs: MCP](https://learn.chatgpt.com/docs/extend/mcp)
- [Gemini CLI 0.74.1: configuration reference](https://github.com/google-gemini/gemini-cli/blob/v0.74.1/docs/reference/configuration.md)
- [AWS docs: AgentCore quotas](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/bedrock-agentcore-limits.html)
- [FastMCP docs: client transports](https://gofastmcp.com/clients/transports)
- [indico-mcp issue 67: attachments that fail only on slow calls](https://github.com/cohm/indico-mcp/issues/67)
