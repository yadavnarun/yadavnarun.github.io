# How many bytes the same 8,000 rows become per return type, and two ways to get them through
# the MCP Python SDK's 1 MiB event limit: paging and resource links.
#
#   uv run --python 3.12 --with mcp==2.4.1 mcp-result-fixes.py
#
# Runs in a few seconds, everything on 127.0.0.1. The orders are made up.
import asyncio, json, logging, socket, threading, time
from typing import Any

import uvicorn
from mcp import Client
from mcp.server.mcpserver import Context, MCPServer
from mcp.types import ResourceLink, TextContent

HINDI = "कृपया इसे पड़ोसी के पास छोड़ दें"        # "please leave it with the neighbour"
ORDERS = [{"id": f"A-{1000 + i}", "status": "shipped", "total": 20, "note": HINDI} for i in range(8000)]
PAGE = 40_000                               # characters of JSON per page
app = MCPServer("orders")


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


@app.tool()
def export_orders() -> list[TextContent | ResourceLink]:
    """Export all orders as files of 1,000."""
    links = [ResourceLink(type="resource_link", name=f"orders from {n}", uri=f"orders://export/{n}")
             for n in range(0, len(ORDERS), 1000)]
    return [TextContent(type="text", text=f"{len(ORDERS)} orders in {len(links)} files"), *links]


@app.resource("orders://export/{start}", mime_type="application/json")
def orders_file(start: int) -> str:
    return json.dumps(ORDERS[start:start + 1000], ensure_ascii=False)


# The same 500 rows, returned in different ways. The progress message makes the newer protocol stream.
@app.tool()
async def as_string(ctx: Context) -> str:
    await ctx.report_progress(1)
    return json.dumps(ORDERS[:500], ensure_ascii=False)


@app.tool()
async def as_indented_string(ctx: Context) -> str:
    await ctx.report_progress(1)
    return json.dumps(ORDERS[:500], ensure_ascii=False, indent=2)


@app.tool()
async def as_list(ctx: Context) -> list[dict[str, Any]]:
    await ctx.report_progress(1)
    return ORDERS[:500]


@app.tool()
async def as_dict(ctx: Context) -> dict[str, Any]:
    await ctx.report_progress(1)
    return {"orders": ORDERS[:500]}


@app.tool(structured_output=False)
async def as_dict_text_only(ctx: Context) -> dict[str, Any]:
    await ctx.report_progress(1)
    return {"orders": ORDERS[:500]}


sent = [0]                                  # bytes of the last tool or resource response


def counted(inner):
    async def outer(scope, receive, send):
        parts = []

        async def spy(message):
            if message["type"] == "http.response.body":
                parts.append(message.get("body", b""))
                if b'"content' in parts[-1]:
                    sent[0] = len(b"".join(parts))
            await send(message)
        await inner(scope, receive, spy if scope["type"] == "http" else send)
    return outer


async def on_progress(progress, total, message):
    pass


async def main():
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    server = uvicorn.Server(uvicorn.Config(counted(app.streamable_http_app()), log_level="critical"))
    threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True).start()
    while not server.started:
        time.sleep(0.02)
    url = f"http://127.0.0.1:{sock.getsockname()[1]}/mcp"

    plain = len(json.dumps({"orders": ORDERS[:500]}, ensure_ascii=False, separators=(",", ":")).encode())
    print(f"500 orders, {plain:,} bytes as compact JSON\n{'':<20}{'2025-11-25':>18}{'2026-07-28, SSE':>20}")
    async with Client(url, mode="legacy") as old, Client(url) as new:
        for tool in ("as_indented_string", "as_string", "as_list", "as_dict", "as_dict_text_only"):
            row = ""
            for client, width in ((old, 18), (new, 20)):
                await client.call_tool(tool, {}, progress_callback=None if client is old else on_progress)
                row += f"{f'{sent[0]:,} ({sent[0] / plain:.1f}x)':>{width}}"
            print(f"{tool:<20}{row}")

        rows, cursor, pages, biggest = [], 0, 0, 0
        while cursor is not None:
            page = (await old.call_tool("list_orders", {"cursor": cursor})).structured_content
            rows, cursor, pages, biggest = rows + page["orders"], page["next_cursor"], pages + 1, max(biggest, sent[0])
        print(f"\npaging: {pages} calls, all rows there: {rows == ORDERS}, biggest response {biggest:,} bytes")

        result, rows, biggest = await old.call_tool("export_orders", {}), [], 0
        print(f"links: tool result {sent[0]:,} bytes", end="")
        for link in result.content[1:]:
            rows += json.loads((await old.read_resource(link.uri)).contents[0].text)
            biggest = max(biggest, sent[0])
        print(f", {len(result.content) - 1} reads, all rows there: {rows == ORDERS}, biggest read {biggest:,} bytes")


if __name__ == "__main__":
    logging.disable(logging.CRITICAL)
    asyncio.run(main())
