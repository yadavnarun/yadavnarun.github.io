#!/usr/bin/env python3
"""tool-name-check-tests.py: tests for tool_name_check.py. Both files in one folder, then:

    python tool-name-check-tests.py

The three server tests need the mcp package (2.x) and are skipped without it. Everything runs on your machine, all made up.
"""
import csv, importlib.util, json, os, pathlib, subprocess, sys, tempfile, time, unittest

import tool_name_check as c

SCRIPT = pathlib.Path(c.__file__).resolve()
SERVER = '''
import sys
from mcp.server.mcpserver import MCPServer
app = MCPServer("x", log_level="ERROR")
for name in sys.argv[1:]:
    app.add_tool(lambda: "RAN", name=name, description="made up")
app.run()
'''


def tools(*names):
    return [{"name": n, "inputSchema": {"type": "object"}} for n in names]


class Cli(unittest.TestCase):
    def setUp(self):
        self.box = tempfile.TemporaryDirectory()
        self.dir = pathlib.Path(self.box.name)
        self.addCleanup(self.box.cleanup)

    def write(self, name, data):
        (self.dir / name).write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")

    def run_it(self, *args):
        r = subprocess.run([sys.executable, str(SCRIPT), *args], cwd=self.dir, capture_output=True, text=True, timeout=90)
        self.assertNotIn("Traceback", r.stderr)
        return r.returncode, r.stdout

    def test_two_servers_one_name(self):
        self.write("shop.json", {"jsonrpc": "2.0", "id": 1, "result": {"tools": tools("search", "a")}})
        self.write("crm.json", {"tools": tools("search", "b")})
        code, out = self.run_it("shop.json", "crm.json")
        self.assertEqual(code, 1, out)
        self.assertIn("SAME      search  <- shop: search, crm: search", out)
        self.assertEqual(self.run_it("--prefix", "{server}_{tool}", "shop.json", "crm.json")[0], 0)

    def test_twice_in_one_server_stays_broken_with_a_prefix(self):
        self.write("shop.json", {"tools": tools("search", "search")})
        self.assertEqual(self.run_it("--prefix", "{server}_{tool}", "shop.json")[0], 1)

    def test_openai_and_anthropic_requests(self):
        self.write("a.json", {"tools": [{"type": "function", "function": {"name": "search"}}]})
        self.write("b.json", {"tools": [{"name": "search", "input_schema": {}}]})
        self.assertEqual(self.run_it("a.json", "b.json")[0], 1)

    def test_almost_is_only_a_warning(self):
        self.write("a.json", tools("getUser", "get_user", "GET-USER", "get.user"))
        code, out = self.run_it("a.json")
        self.assertIn("ALMOST    getUser, get_user, GET-USER, get.user", out)
        self.assertIn("BAD CHARS get.user", out)
        self.assertEqual(code, 1)
        self.write("a.json", tools("getUser", "get_user"))
        self.assertEqual(self.run_it("a.json")[0], 0)

    def test_length_after_the_prefix(self):
        self.write("s.json", tools("t" * 62))
        self.assertEqual(self.run_it("s.json")[0], 0)                                       # 62 is fine, the preview is 64
        self.assertNotIn("TOO LONG", self.run_it("s.json")[1])
        self.write("s.json", tools("t" * 63))
        code, out = self.run_it("s.json")
        self.assertEqual(code, 0)
        self.assertIn("65 characters, limit 64", out)
        self.assertEqual(self.run_it("--prefix", "{server}_{tool}", "s.json")[0], 1)
        self.assertEqual(self.run_it("--limit", "128", "--prefix", "{server}_{tool}", "s.json")[0], 0)

    def test_prefix_makes_a_new_clash(self):
        self.write("shop.json", tools("eu_search"))
        self.write("shop_eu.json", tools("search"))
        code, out = self.run_it("shop.json", "shop_eu.json")
        self.assertEqual(code, 0)
        self.assertIn("SAME      shop_eu_search", out)
        self.assertEqual(self.run_it("--prefix", "{server}_{tool}", "shop.json", "shop_eu.json")[0], 1)
        self.assertEqual(self.run_it("--prefix", "{server}__{tool}", "shop.json", "shop_eu.json")[0], 0)

    def test_csv(self):
        self.write("a.json", tools("x", "x"))
        self.run_it("a.json", "--csv", "out.csv")
        with open(self.dir / "out.csv", newline="", encoding="utf-8") as f:
            self.assertEqual(list(csv.reader(f))[1], ["{tool}", "SAME", "x", "a: x | a: x"])

    def test_things_that_must_not_pass(self):
        for text in ('{"tools": []}', '{"tools": [{"nme": "x"}]}', '{"tools": [{"name": "x"}], "nextCursor": "2"}', "{", "[" * 200_000,
                     '{"a": 1}', '"x"', '{"tools": [{"name": ""}]}', '{"tools": [{"name": "x"}], "tools": [{"name": "x"}]}'):
            self.write("bad.json", text)
            code, out = self.run_it("bad.json")
            self.assertEqual(code, 2, text[:60] + out)
        self.assertEqual(self.run_it("missing.json")[0], 2)
        self.assertEqual(self.run_it()[0], 2)
        self.write("ok.json", tools("x"))
        self.assertEqual(self.run_it("--prefix", "{server}", "ok.json")[0], 2)
        self.assertEqual(self.run_it("ok.json", "ok.json")[0], 2)
        self.write("empty.json", {"tools": []})
        self.assertEqual(self.run_it("ok.json", "empty.json")[0], 2)                         # one good file doesn't hide an empty one

    def test_caps(self):
        self.write("big.json", tools(*(f"t{i}" for i in range(c.MAX_TOOLS + 1))))
        self.assertEqual(self.run_it("big.json")[0], 2)
        self.write("many.json", tools("x" * 100_000, *(f"t.{i}" for i in range(2000))))
        code, out = self.run_it("many.json")
        self.assertEqual(code, 1)
        self.assertLess(len(out), 40_000)
        self.write("full.json", tools(*(f"t{i}" for i in range(c.MAX_TOOLS))))
        self.assertEqual(self.run_it("full.json")[0], 0)
        self.assertEqual(self.run_it("s" * 20_000 + "=full.json")[0], 2)                     # 200 million characters
        self.write("same.json", tools(*["x"] * 2000))
        self.assertLess(len(self.run_it("same.json")[1]), 1000)
        self.write("key.json", '{"%s": 1, "%s": 2}' % (("k" * 1_000_000,) * 2))
        code, out = self.run_it("key.json")
        self.assertEqual(code, 2)
        self.assertLess(len(out), 1000)

    def test_braces_in_a_name_stay(self):
        self.assertIn("a{tool}_x, a{tool}_X", c.line(*c.problems({"a{tool}": ["x", "X"]}, "{server}_{tool}")[0], 64))

    def test_odd_characters_are_visible(self):
        self.write("a.json", tools("s\u0435arch", "search", "bad\x1b[31m"))
        out = self.run_it("a.json")[1]
        self.assertIn(r"s\u0435arch", out)
        self.assertNotIn("\x1b", out)
        self.write("half.json", '[{"name": "\\ud800x"}]')                                    # half an emoji, can't be saved as it is
        self.assertEqual(self.run_it("half.json", "--csv", "out.csv")[0], 1)
        self.assertIn(r"\ud800x", (self.dir / "out.csv").read_text(encoding="utf-8"))

    @unittest.skipUnless(importlib.util.find_spec("mcp"), "needs mcp")
    def test_config_with_real_servers(self):
        self.write("server.py", SERVER)
        spec = lambda *names: {"command": sys.executable, "args": ["server.py", *names]}
        self.write("mcp.json", {"mcpServers": {"shop": spec("search", "a"), "crm": spec("search")}})
        code, out = self.run_it("--config", "mcp.json")
        self.assertEqual(code, 1, out)
        self.assertIn("shop: search, crm: search", out)
        self.assertIn("3 tools from 2 servers", out)

    @unittest.skipUnless(importlib.util.find_spec("mcp"), "needs mcp")
    def test_config_with_a_dead_server_keeps_the_key_quiet(self):
        self.write("mcp.json", {"mcpServers": {"x": {"command": sys.executable, "args": ["-c", "raise SystemExit(1)"], "env": {"K": "sekret"}}}})
        code, out = self.run_it("--config", "mcp.json")
        self.assertEqual(code, 2, out)
        self.assertNotIn("sekret", out)

    @unittest.skipUnless(importlib.util.find_spec("mcp"), "needs mcp")
    def test_config_with_a_silent_server(self):
        self.write("mcp.json", {"mcpServers": {"x": {"command": sys.executable, "args": ["-c", "import time; time.sleep(60)"]}}})
        start = time.monotonic()
        self.assertEqual(self.run_it("--config", "mcp.json", "--timeout", "3")[0], 2)
        self.assertLess(time.monotonic() - start, 40)

    def test_same_server_twice_in_config(self):
        self.write("mcp.json", '{"mcpServers": {"x": {"url": "http://127.0.0.1:9"}, "x": {"url": "http://127.0.0.1:9"}}}')
        self.assertIn("twice", self.run_it("--config", "mcp.json")[1])


class Library(unittest.TestCase):
    def test_check_raises(self):
        with self.assertRaisesRegex(c.ToolNameError, "SAME      search"):
            c.check({"mine": ["search"], "shop": ["search"]})
        with self.assertRaisesRegex(c.ToolNameError, "TOO LONG"):
            c.check({"mine": ["t" * 65]})

    def test_check_passes(self):
        self.assertIsNone(c.check({"mine": ["search"], "shop": ["search"]}, prefix="{server}_{tool}"))
        self.assertIsNone(c.check({"mine": ["getUser", "get_user"]}))


if __name__ == "__main__":
    unittest.main()
