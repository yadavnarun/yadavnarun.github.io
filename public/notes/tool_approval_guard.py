#!/usr/bin/env python3
"""tool_approval_guard.py: stop at startup if a live tool has no approval decision.

You keep two lists: tools a person must approve ("ask") and tools that may run alone ("run").
The guard stops when
  - a live tool is in neither list (new, forgotten, or misspelled in your list)
  - a name in your lists isn't a live tool (misspelled, renamed, removed)
  - a name is in both lists, or two live tools share a name

In your app:
    from tool_approval_guard import Policy
    policy = Policy(ask=["refund_order"], run=["list_orders"])
    policy.check(tool.name for tool in live_tools)      # raises ApprovalListError
    policy.asks("some_tool")                            # True unless it's only in "run"

From a shell or CI, against a streamable HTTP MCP server (needs the mcp package, tested on 2.4.1):
    python tool_approval_guard.py --url http://127.0.0.1:8000/mcp --policy approvals.json
    approvals.json: {"ask": ["refund_order"], "run": ["list_orders"]}
Exit code: 0 = the lists match, 1 = they don't, 2 = couldn't check. It only lists tools, it never calls one.

It compares names. A tool that keeps its name and changes what it does will pass. MIT licence.
"""
import argparse
import asyncio
import difflib
import json
import sys

MAX_TOOLS, MAX_PAGES, MAX_NAME, MAX_SHOWN = 2000, 100, 256, 20


class ApprovalListError(Exception):
    """The live tool list and the approval lists don't match."""


def names(value, where):
    """A list of names. A bare string is refused, because "abc" would become a, b, c."""
    if isinstance(value, (str, bytes, dict)):
        raise ApprovalListError(f"{where} must be a list of tool names, got {type(value).__name__}")
    out = []
    for name in value:
        if not isinstance(name, str) or not name or len(name) > MAX_NAME:
            raise ApprovalListError(f"{where} has something that isn't a name of 1 to {MAX_NAME} characters")
        out.append(name)
        if len(out) > MAX_TOOLS:
            raise ApprovalListError(f"{where} has more than {MAX_TOOLS} names, not checking")
    return out


class Policy:
    def __init__(self, ask=(), run=()):
        self.ask, self.run = frozenset(names(ask, '"ask"')), frozenset(names(run, '"run"'))

    def asks(self, name):
        """Use this as the live rule. A tool nobody has listed waits for a person, and so does one in both lists."""
        return name in self.ask or name not in self.run

    def problems(self, live):
        live = names(live, "the live tool list")
        seen, found = set(live), []
        listed = self.ask | self.run
        for name in sorted({n for n in live if live.count(n) > 1} if len(seen) < len(live) else ()):
            found.append(f"two live tools are called {name!a}")
        for name in sorted(self.ask & self.run):
            found.append(f"{name!a} is in both lists")
        for name in sorted(seen - listed):
            found.append(f"live tool {name!a} has no decision")
        for i, name in enumerate(sorted(listed - seen)):
            close = difflib.get_close_matches(name, sorted(seen - listed), 1, 0.6) if i < MAX_SHOWN else []
            found.append(f"{name!a} is listed but isn't a live tool"
                         + (f", did you mean {close[0]!a}?" if close else ""))
        return found

    def check(self, live):
        found = self.problems(live)
        if found:
            more = [f"and {len(found) - MAX_SHOWN} more"] if len(found) > MAX_SHOWN else []
            raise ApprovalListError("\n".join(found[:MAX_SHOWN] + more))


async def live_names(url):
    """Every tool name the server lists right now, all pages, never from the client's cache."""
    from mcp import Client
    found, cursor = [], None
    async with Client(url) as client:
        for _ in range(MAX_PAGES):
            page = await client.list_tools(cursor=cursor, cache_mode="bypass")
            found += [tool.name for tool in page.tools]
            cursor = page.next_cursor
            if cursor is None:
                return found
            if len(found) > MAX_TOOLS:
                break
    raise RuntimeError(f"the tool list didn't end within {MAX_PAGES} pages and {MAX_TOOLS} tools")


def main():
    p = argparse.ArgumentParser(description="Compare a live MCP tool list with your approval lists.")
    p.add_argument("--url", required=True)
    p.add_argument("--policy", required=True)
    p.add_argument("--timeout", type=float, default=30)
    a = p.parse_args()
    try:
        with open(a.policy, encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict) or set(data) - {"ask", "run"}:
            raise ValueError('the policy file must be an object with only "ask" and "run"')
        policy = Policy(**data)
        live = asyncio.run(asyncio.wait_for(live_names(a.url), a.timeout))
    except Exception as e:
        print(f"COULD NOT CHECK: {type(e).__name__}: {str(e)[:300]}", file=sys.stderr)
        return 2
    try:
        policy.check(live)
    except ApprovalListError as e:
        print(f"STOP\n{e}", file=sys.stderr)
        return 1
    print(f"OK: {len(live)} live tools, {len(policy.ask)} ask, {len(policy.run)} run alone")
    return 0


if __name__ == "__main__":
    sys.exit(main())
