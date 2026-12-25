---
name: MCP tool timeouts
kind: Debugging
short: The default tool-call timeout in each MCP client and SDK, what progress does to it, and what your tool keeps doing after the client has left.
metaTitle: MCP Tool Timeout Defaults, and What Keeps Running After
metaDesc: Default MCP tool timeouts per client and SDK, from 5 seconds to 28 hours, whether progress resets them, and a test of what runs on after a timeout.
h1: MCP tool timeouts: the default per client, and what keeps running after
published: 2026-12-25
updated: 2026-12-25
order: 17
group: Engineering
services: llm-application-development, ai-automation
related: llm-sdk-default-timeouts-retries, llm-stream-cut-off-no-error, asyncio-event-loop-blocked, mcp-tool-result-too-large-1048576-byte-limit, langgraph-retry-policy-default-errors-tool-runs-twice, agent-tool-approval-unlisted-tools-run, mcp-input-should-be-a-valid-list-json-string, mcp-attempted-to-exit-cancel-scope-different-task
---

There is no standard MCP tool timeout. The TypeScript SDK gives up after 60 seconds, the OpenAI Agents SDK after 5, Codex after 300, Gemini CLI after 10 minutes. Progress messages usually don't extend it. And the tool can keep running after the client has left: in my tests with the Python SDK, sync tools finished their work as long as the server stayed up, and async tools stopped halfway whenever the cancel reached them.

## Default timeout per client and SDK

^ One tools/call, nothing configured. Checked 24 December 2026. "Ran" means I timed it, "read" means I read the source at that version, "docs" and "forum" mean I couldn't look inside.
| Client or SDK | Default | Does progress reset it? | Setting | How I know |
|---|---|---|---|---|
| Claude Code | [About 28 hours](https://code.claude.com/docs/en/mcp) in total. Also an idle limit: 30 min on stdio, 5 min on HTTP | The idle limit, yes. The total, no | `timeout` per server or `MCP_TOOL_TIMEOUT`, in ms | Docs, not verified |
| claude.ai, Claude Desktop | [240 s](https://claude.com/docs/connectors/building) | Not documented there | None listed there | Docs, not verified |
| Cline 4.1.30 | [60 s](https://github.com/cline/cline/blob/v4.1.30/sdk/packages/shared/src/mcp.ts#L10) | No | `timeout`, in **seconds**, capped at 3600 | Read |
| Codex 0.180.0 | [300 s](https://github.com/openai/codex/blob/rust-v0.180.0/codex-rs/codex-mcp/src/rmcp_client.rs#L128) | No | `tool_timeout_sec` | Read |
| Cursor CLI | [60 s](https://forum.cursor.com/t/160548) | No | None, [as of July](https://forum.cursor.com/t/163925) | Forum, not verified |
| Cursor IDE | [Around 60 minutes](https://forum.cursor.com/t/163925), said on 2 July, maybe before that month's timeout change | [Yes, since July](https://forum.cursor.com/t/160548) | None, as of July | Forum, not verified |
| FastMCP client 4.2.11 | [None](https://github.com/PrefectHQ/fastmcp/blob/v4.2.11/fastmcp_slim/fastmcp/client/client.py#L457) | No | `timeout`, in seconds | Read |
| Gemini CLI 0.74.1 | [10 min](https://github.com/google-gemini/gemini-cli/blob/v0.74.1/packages/core/src/tools/mcp-client.ts#L106) | No | `timeout`, in **ms** | Read |
| Goose 1.64.0 | [300 s](https://github.com/aaif-goose/goose/blob/v1.64.0/crates/goose/src/config/extensions.rs#L10) | Didn't trace it | `timeout`, in seconds | Read, default only |
| LangChain 1.7.1, `MCPAdapter` | [300 s](https://github.com/langchain-ai/langchain/blob/langchain%3D%3D1.7.1/libs/langchain_v1/langchain/mcp/adapter.py#L82) | No | Pass your own FastMCP client | Read |
| OpenAI Agents SDK 0.30.0, Python | [5 s](https://github.com/openai/openai-agents-python/blob/v0.30.0/src/agents/mcp/server.py#L2291) | No, it doesn't ask for progress | `client_session_timeout_seconds` | Ran |
| Pydantic AI 2.84.0, `MCPToolset` | [300 s](https://github.com/pydantic/pydantic-ai/blob/v2.84.0/pydantic_ai_slim/pydantic_ai/mcp.py#L1324) | No | `read_timeout`, in seconds | Read |
| Python SDK 1.30.0 | [None in the session](https://github.com/modelcontextprotocol/python-sdk/blob/v1.30.0/src/mcp/shared/session.py#L192). The HTTP client has [its own 300 s read limit](https://github.com/modelcontextprotocol/python-sdk/blob/v1.30.0/src/mcp/shared/_httpx_utils.py#L15) | One you set, no | `read_timeout_seconds`, a `timedelta` | Read |
| Python SDK 2.4.1 | None on stdio. On HTTP, [300 s of silence](https://github.com/modelcontextprotocol/python-sdk/blob/v2.4.1/src/mcp/shared/_httpx_utils.py#L14) | The HTTP limit, yes. One you set, no | `read_timeout_seconds`, a number | Ran |
| TypeScript SDK 1.32.3 and 2.6.0 | [60 s](https://github.com/modelcontextprotocol/typescript-sdk/blob/1.32.3/src/shared/protocol.ts#L106) | Off by default | `timeout`, in ms, and `resetTimeoutOnProgress` | Read |
| VS Code 1.151.1 | No timer in [the request code](https://github.com/microsoft/vscode/blob/1.151.1/src/vs/workbench/contrib/mcp/common/mcpServerRequestHandler.ts#L229) | Nothing to reset | None found | Read |

`MCP error -32001: Request timed out` is how the TypeScript SDK 1.x words it. If you see it at 60 seconds, the client probably never passed its own `timeout`.

Five things in there that are easy to miss:

- **Codex's docs and code disagree.** [The docs](https://learn.chatgpt.com/docs/extend/mcp) say the default is 60. The source at 0.180.0 says 300. At 0.140.0 it was 120. Set `tool_timeout_sec` yourself and stop caring.
- **Seconds or milliseconds.** `"timeout": 60000` is a minute in Gemini CLI and Claude Code. In Cline it's 60,000 seconds, which gets cut to an hour.
- **In TypeScript, `resetTimeoutOnProgress` does nothing alone.** The SDK only asks the server for progress if you also pass an `onprogress` callback. Add `maxTotalTimeout` too, because with the reset on there's no upper limit by default.
- **"No timeout" in Python isn't quite true over HTTP.** My silent 7 minute call died after 300.0 seconds with `SSE stream ended without a response`. That's the read limit of the HTTP client underneath. I set it to 3 seconds and sent progress every second, and an 8 second call went through, so any traffic keeps it alive. My test server stays completely silent. The Python SDK's own server [pings every 15 seconds](https://github.com/modelcontextprotocol/python-sdk/blob/v2.4.1/src/mcp/server/_streamable_http_modern.py#L146) on protocol 2026-07-28, so there I'd expect the call to survive. I read that part and didn't run it.
- **Claude Code has a third timer.** HTTP servers get [60 seconds to start responding](https://code.claude.com/docs/en/mcp). And after two minutes, a call in the main conversation moves to the background. The call is still alive then.

## Measure your own client

Defaults move, and some of these clients are closed. So here's a server with one tool, `sleep`, that writes down everything that happens to the call. One file, Python standard library, stdio and HTTP: [mcp-sleep-server.py](/notes/mcp-sleep-server.py).

```json for a stdio client
{ "mcpServers": { "sleep": { "command": "python3", "args": ["/full/path/mcp-sleep-server.py"] } } }
```

For HTTP, run `python3 mcp-sleep-server.py --http 8765` and point the client at `http://127.0.0.1:8765/mcp`. Then:

1. Ask for `sleep` with `seconds=900` and `progress_every=0`. The log shows the plain limit.
2. Ask again with `progress_every=10`. If it lives longer, progress resets the clock.
3. Read `~/mcp-sleep.log`.

This is the Python SDK with a 5 second timeout and progress every 2:

```text ~/mcp-sleep.log
23:37:54 client mcp 0.1.0, protocol 2026-07-28 (server/discover)
23:37:54 call 2: sleep 900s, progress every 2s
23:37:56 call 2: progress 1 at 2.0s
23:37:58 call 2: progress 2 at 4.1s
23:37:59 got notifications/cancelled for call 2, reason: timed out after 5s
23:37:59 call 2: CANCEL MESSAGE after 5.0s
```

Two progress messages, still dead at 5.0. It also tells you how the client left: `CANCEL MESSAGE`, `CLIENT HUNG UP`, or `FINISHED ... nobody told me to stop`. That last one, after your client already showed an error, means your tools run on as orphans. `CLIENT HUNG UP` on protocol 2025-11-25 can mean the same, see row 3 of the next table.

## Does the tool keep running after the timeout?

The spec changed its mind about this. Over HTTP, the old and the new revision say opposite things about a dropped connection.

[Revision 2025-11-25](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports), word for word:

```text 2025-11-25, Streamable HTTP
Disconnection SHOULD NOT be interpreted as the client cancelling its request.
To cancel, the client SHOULD explicitly send an MCP CancelledNotification.
```

[Revision 2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28/basic/patterns/cancellation):

```text 2026-07-28, Streamable HTTP
Closing the SSE response stream is the cancellation signal.
The server MUST treat a client disconnect as cancellation of that request.
No notifications/cancelled message is required or expected.
```

The [changelog](https://modelcontextprotocol.io/specification/2026-07-28/changelog) doesn't use the word "cancel" once. What it does say is that a broken stream loses the request, and "clients **MUST** re-issue it as a new request with a new request ID". Keep that in mind for the next part. On stdio the signal is the same in both: the client sends `notifications/cancelled`.

So much for the text. I wrote a server with the Python SDK whose tools write line 1, work for 3 seconds, then write line 2. The client gives up after 1 second, and the server stays up.

^ mcp 2.4.1 on both ends, Python 3.12, macOS. What was in the database afterwards
| How the client leaves | Protocol | `async def` tool | Plain `def` tool |
|---|---|---|---|
| SDK client times out, stdio | both | **line 1 only** | both lines |
| SDK client times out, HTTP | both | **line 1 only** | both lines |
| Connection drops, HTTP | 2025-11-25 | both lines | both lines |
| Connection drops, HTTP | 2026-07-28 | **line 1 only** | both lines |
| Connection drops, HTTP, `json_response=True` | 2026-07-28 | both lines | both lines |

**A plain `def` tool never stopped while the server was up.** The SDK runs it in a thread, and Python can't kill a thread. The client gets an error, the work happens anyway.

**On stdio, closing the client can still kill it.** The client owns the server process there, and my script keeps the client open after the timeout. In a separate run with 6 seconds of work I closed it right away, and the plain `def` tool and the shielded one from the script both ended at line 1. With 2 seconds of work both finished, because the SDK [waits 2 seconds](https://github.com/modelcontextprotocol/python-sdk/blob/v2.4.1/src/mcp/client/stdio.py#L68) before it kills the server.

**An `async def` tool stops at its next `await`.** That sounds nicer until you look at the data. Line 1 was written, line 2 wasn't. If those are "charge the card" and "save the receipt", you now have a charge without a receipt.

**Rows 3 and 4 are the same server and the same code.** Only the protocol version in the request changed. So when a client moves to the new revision, a wifi hiccup that used to be harmless can cut your async tools in half.

**Row 5 is a setting.** With `json_response=True`, the Python SDK [ignores the disconnect](https://github.com/modelcontextprotocol/python-sdk/blob/v2.4.1/src/mcp/server/_streamable_http_modern.py#L496) unless you also pass `json_cancel_on_disconnect=True`.

### Clients that never tell the server

All of that assumes the client says something. Python SDK 1.x doesn't: on a timeout it raises an error locally and sends nothing. That was [reported this month](https://github.com/modelcontextprotocol/python-sdk/issues/3990) and closed as not planned: 1.x only gets critical fixes, and 2.x already sends the cancel. The reporter tested CrewAI, Semantic Kernel, smolagents and CAMEL, which still sit on 1.x, and in all four the tool ran to the end. CrewAI also retried, so three copies ran. I read the 1.30.0 code and it matches, but I didn't rerun those four.

From the source, the TypeScript SDK and Codex do tell the server when they time out. Cline's own [stdio client](https://github.com/cline/cline/blob/v4.1.30/sdk/packages/core/src/extensions/mcp/client.ts#L620) rejects the call locally, and I found no cancel message in that file.

On a Node server, a cancel only aborts a signal that your handler receives. If your handler never looks at the signal, it keeps going. I read that in the SDK and didn't run it.

## Make the tool survive it

The dangerous bit is the retry. The model sees "timed out", thinks nothing happened, and calls again. I did that to a `create_order` tool:

```text from mcp-timeout-orphans.py
new key each time  Request 'tools/call' timed out
new key each time  Request 'tools/call' timed out
new key each time  orders in the database: 2
same key           Request 'tools/call' timed out
same key           already running, nothing started
same key           already done, nothing started
same key           orders in the database: 1
```

Two orders without a stable key, one with it. The tool writes the key down before it does anything slow:

```python record first, then work (trimmed)
@app.tool()
def create_order(key: str) -> str:
    with sqlite3.connect(db) as c:      # key is the primary key, so a second insert does nothing
        new = c.execute("insert or ignore into orders values (?, 'running')", (key,)).rowcount
    if not new:
        return f"already {state_of(key)}, nothing started"
    time.sleep(WORK)                    # the slow part
    with sqlite3.connect(db) as c:
        c.execute("update orders set state = 'done' where key = ?", (key,))
    return "done"
```

What I'd do for any tool that changes something:

1. **Use a key that means something,** like the cart ID or the ticket number. The JSON-RPC request ID is useless here, because every retry gets a new one. A random key the model makes up is risky too, since it can make up another one.
2. **Answer the retry with the state.** "Already running, nothing started" gives the model something true to say.
3. **Don't leave writes in half.** Put them in one transaction. In async Python you can also wrap the critical part in `anyio.CancelScope(shield=True)`: the shielded version wrote both lines in every row of my table. It won't survive a killed process.
4. **Clean up stuck keys.** If the process dies while a key says "running", nobody will ever finish it. Store a start time and decide what "too old" means.
5. **For anything over a minute, return a job ID** and add a second tool that checks it. 60 seconds is the most common short limit in the table. The OpenAI Agents SDK has 5, so raise that one on the client.

And if you own the client, set the timeout yourself, per server. Then the table at the top is somebody else's problem.

## What I didn't check

- I ran the Python SDK 2.4.1 and the OpenAI Agents SDK 0.30.0. Everything else is source, docs or forum, as marked. A constant in the source can still be overridden somewhere I didn't look.
- Claude Code, Claude Desktop, claude.ai and Cursor are not verified. Use the sleep server.
- The grid is one SDK on one laptop, with a local connection and no proxy. A proxy or gateway in the middle has its own timeouts.
- Tasks, the MCP extension for long jobs, are a separate mechanism with their own cancel. I didn't test them.

[mcp-timeout-orphans.py](/notes/mcp-timeout-orphans.py) runs the whole grid and the retry in about 45 seconds: `uv run --python 3.12 --with mcp==2.4.1 mcp-timeout-orphans.py`.

## Quick answers

### How do I fix MCP error -32001: Request timed out?

Raise the timeout in the client, because the client is the one that gave up. The setting is in the first table. If the client has none, make the tool answer fast with a job ID and check on it with a second tool.

### Do MCP progress notifications extend the timeout?

Usually not. The spec only says clients MAY reset the clock. In the TypeScript SDK it's off by default, and the Python SDK 2.4.1 ignored progress when I tested it. Claude Code's docs say progress counts for its idle limit but not for the total.

## Sources

- [MCP specification 2025-11-25: transports](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports)
- [MCP specification 2026-07-28: cancellation](https://modelcontextprotocol.io/specification/2026-07-28/basic/patterns/cancellation)
- [MCP specification 2026-07-28: Streamable HTTP](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http)
- [MCP specification 2026-07-28: changelog](https://modelcontextprotocol.io/specification/2026-07-28/changelog)
- [Python SDK issue 3990: 1.x sends no cancel on timeout](https://github.com/modelcontextprotocol/python-sdk/issues/3990)
- [Claude Code docs: MCP](https://code.claude.com/docs/en/mcp)
- [Claude docs: build an MCP server, size and timeout limits](https://claude.com/docs/connectors/building)
- [Codex docs: MCP](https://learn.chatgpt.com/docs/extend/mcp)
- [Cursor forum: tool-call timeout and progress](https://forum.cursor.com/t/160548)
- [Cursor forum: 60 second limit in the CLI](https://forum.cursor.com/t/163925)
