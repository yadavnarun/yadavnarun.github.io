#!/usr/bin/env python3
"""tool-approval-guard-tests.py: the guard against a real MCP server on 127.0.0.1.

    python tool-approval-guard-tests.py      (tool_approval_guard.py must be in the same folder)

Needs the mcp package (tested on 2.4.1), which brings uvicorn. The tools are made up. No internet, no keys.
The server hands out its tool list two at a time, so a guard that reads only the first page fails here.
"""
import contextlib, json, os, pathlib, socket, subprocess, sys, tempfile, threading, time, unittest

import uvicorn
from mcp import types
from mcp.server.lowlevel import Server

import tool_approval_guard as guard

GUARD = pathlib.Path(guard.__file__)


class Shop:
    def __init__(self, *tools, endless=False):
        self.tools, self.calls = list(tools), []

        async def list_tools(ctx, params):
            start = int((params and params.cursor) or 0)
            page = [types.Tool(name=n, input_schema={"type": "object"}) for n in self.tools[start:start + 2]]
            more = endless or start + 2 < len(self.tools)
            return types.ListToolsResult(tools=page, next_cursor=str(start + 2) if more else None)

        async def call_tool(ctx, params):
            self.calls.append(params.name)
            return types.CallToolResult(content=[])
        self.server = Server("shop", on_list_tools=list_tools, on_call_tool=call_tool)

    @contextlib.contextmanager
    def serve(self):
        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        server = uvicorn.Server(uvicorn.Config(self.server.streamable_http_app(), log_level="critical"))
        thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        while not server.started:
            time.sleep(0.01)
        try:
            yield f"http://127.0.0.1:{sock.getsockname()[1]}/mcp"
        finally:
            server.should_exit = server.force_exit = True
            thread.join(10)


def cli(url, policy):
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "approvals.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(policy, f)
        r = subprocess.run([sys.executable, str(GUARD), "--url", url, "--policy", path, "--timeout", "20"],
                           capture_output=True, text=True, timeout=60)
    return r.returncode, r.stdout + r.stderr


class AgainstARealServer(unittest.TestCase):
    good = {"ask": ["refund_order", "delete_order"], "run": ["list_orders"]}

    def test_every_tool_decided(self):
        shop = Shop("list_orders", "refund_order", "delete_order")
        with shop.serve() as url:
            code, out = cli(url, self.good)
        self.assertEqual((code, shop.calls), (0, []), out)
        self.assertIn("OK: 3 live tools", out)

    def test_unlisted_tool_on_the_second_page(self):
        with Shop("list_orders", "refund_order", "delete_order").serve() as url:
            code, out = cli(url, {"ask": ["refund_order"], "run": ["list_orders"]})
        self.assertEqual(code, 1, out)
        self.assertIn("live tool 'delete_order' has no decision", out)

    def test_misspelled_name(self):
        with Shop("list_orders", "refund_order").serve() as url:
            code, out = cli(url, {"ask": ["refund_orders"], "run": ["list_orders"]})
        self.assertEqual(code, 1, out)
        self.assertIn("live tool 'refund_order' has no decision", out)
        self.assertIn("'refund_orders' is listed but isn't a live tool, did you mean 'refund_order'?", out)

    def test_tool_that_shows_up_later(self):
        shop = Shop("list_orders", "refund_order")
        policy = {"ask": ["refund_order"], "run": ["list_orders"]}
        with shop.serve() as url:
            before, _ = cli(url, policy)
            shop.tools.append("delete_order")
            after, out = cli(url, policy)
        self.assertEqual((before, after), (0, 1), out)
        self.assertIn("'delete_order' has no decision", out)

    def test_endless_list_is_not_a_pass(self):
        with Shop("list_orders", endless=True).serve() as url:
            code, out = cli(url, {"run": ["list_orders"]})
        self.assertEqual(code, 2, out)
        self.assertIn("didn't end", out)

    def test_no_server_is_not_a_pass(self):
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))         # bound but not listening, so nobody answers
            code, out = cli(f"http://127.0.0.1:{s.getsockname()[1]}/mcp", self.good)
        self.assertEqual(code, 2, out)

    def test_bad_policy_file(self):
        self.assertEqual(cli("http://127.0.0.1:9/mcp", {"asks": ["refund_order"]})[0], 2)


class NamesOnly(unittest.TestCase):
    def problems(self, live, **lists):
        return "\n".join(guard.Policy(**lists).problems(live))

    def test_unknown_tools_ask(self):
        p = guard.Policy(ask=["refund_order"], run=["list_orders"])
        self.assertEqual([p.asks(n) for n in ("list_orders", "refund_order", "brand_new")], [False, True, True])

    def test_in_both_lists(self):
        self.assertIn("in both lists", self.problems(["a"], ask=["a"], run=["a"]))
        self.assertTrue(guard.Policy(ask=["a"], run=["a"]).asks("a"))

    def test_two_live_tools_with_one_name(self):
        self.assertIn("two live tools", self.problems(["a", "a"], run=["a"]))

    def test_no_live_tools(self):
        self.assertIn("isn't a live tool", self.problems([], run=["a"]))

    def test_lookalike_letter_is_visible(self):
        self.assertIn(r"r\u0435fund_order", self.problems(["refund_order"], ask=["r\u0435fund_order"]))

    def test_bare_string_is_refused(self):
        with self.assertRaises(guard.ApprovalListError):
            guard.Policy(ask="refund_order")

    def test_too_many_tools(self):
        with self.assertRaises(guard.ApprovalListError):
            guard.Policy().problems(f"t{i}" for i in range(10**9))

    def test_big_mismatch_stays_short(self):
        p = guard.Policy(ask=[f"tool_{i}" for i in range(2000)])
        with self.assertRaises(guard.ApprovalListError) as e:
            p.check(f"tool-{i}" for i in range(2000))
        self.assertIn("and 3980 more", str(e.exception))


if __name__ == "__main__":
    unittest.main()
