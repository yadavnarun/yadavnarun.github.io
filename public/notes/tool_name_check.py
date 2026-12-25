#!/usr/bin/env python3
"""tool_name_check.py: refuse to start when two agent tools share a name.

    python tool_name_check.py shop=shop.json crm=crm.json       saved tools/list replies, or a tools array from a request
    python tool_name_check.py --config mcp.json                 ask the servers in your own MCP config
    python tool_name_check.py --prefix "{server}_{tool}" ...    check the names you get with a prefix
    options: --limit 64   --csv names.csv

SAME = identical, ALMOST = differs only by case or by - _ . and spaces, TOO LONG = over the limit, BAD CHARS = outside
a-z A-Z 0-9 _ -. ALMOST is a warning, the other three fail. Exit code: 0 fine, 1 a name problem, 2 couldn't check.

--config starts your stdio servers with the command in that file, like your client does, and only asks for tools/list.
It needs the mcp package (2.x). Everything else is standard library, Python 3.10+. In your own code:

    from tool_name_check import check
    check({"my functions": [...], "shop": [...], "crm": [...]})     # raises ToolNameError
"""
import argparse, asyncio, csv, json, os, re, sys
from collections import defaultdict

MAX_TOOLS, MAX_BYTES, MAX_TEXT, MAX_LINES = 10_000, 20_000_000, 50_000_000, 50


class ToolNameError(ValueError):
    pass


class CannotCheck(Exception):
    pass


def problems(servers, prefix="{tool}", limit=64):
    """servers: {server name: [tool names]} -> [(kind, final names, where they come from)]"""
    pairs = [(s, t) for s, tools in servers.items() for t in tools]
    if len(pairs) > MAX_TOOLS:
        raise CannotCheck(f"more than {MAX_TOOLS} tools")
    per_server, per_tool = prefix.count("{server}") + 1, prefix.count("{tool}") + 1
    if sum(len(prefix) + per_server * len(s) + per_tool * len(t) for s, t in pairs) > MAX_TEXT:
        raise CannotCheck(f"the names add up to more than {MAX_TEXT // 10**6} million characters")
    rows = [(re.sub(r"\{(server|tool)\}", lambda m: s if m[1] == "server" else t, prefix), f"{s}: {t}") for s, t in pairs]
    exact, loose, found = defaultdict(list), defaultdict(dict), []
    for name, source in rows:
        exact[name].append(source)
        loose[re.sub(r"[-_.\s]", "", name).casefold() or name][name] = None
    for name, sources in exact.items():
        if len(sources) > 1:
            found.append(("SAME", [name], sources))
    for names in loose.values():
        if len(names) > 1:
            found.append(("ALMOST", list(names), [s for n in names for s in exact[n]]))
    for name, sources in exact.items():
        if len(name) > limit:
            found.append(("TOO LONG", [name], sources))
        if not re.fullmatch(r"[A-Za-z0-9_-]+", name):
            found.append(("BAD CHARS", [name], sources))
    return found


def line(kind, names, sources, limit):
    def short(items):
        text = ", ".join(ascii(i)[1:-1][:140] for i in items[:6])
        return text + (f" and {len(items) - 6} more" if len(items) > 6 else "")
    size = f" ({len(names[0])} characters, limit {limit})" if kind == "TOO LONG" else ""
    return f"{kind:9} {short(names)}{size}  <- {short(sources)}"


def check(servers, prefix="{tool}", limit=64):
    """Call this once at startup, with every name the model will get. Raises ToolNameError."""
    bad = [line(*p, limit) for p in problems(servers, prefix, limit) if p[0] != "ALMOST"]
    if bad:
        raise ToolNameError("tool names clash or don't fit:\n" + "\n".join(bad[:MAX_LINES]))


def no_repeats(pairs):
    seen = dict(pairs)
    if len(seen) < len(pairs):
        twice = {k for k, _ in pairs if [p[0] for p in pairs].count(k) > 1} if len(pairs) < 1000 else "a key"
        raise CannotCheck(f"the same key is in one JSON object twice: {twice}")
    return seen


def read_json(path):
    try:
        if os.path.getsize(path) > MAX_BYTES:
            raise CannotCheck(f"{path} is over {MAX_BYTES // 10**6} MB")
        with open(path, encoding="utf-8-sig") as f:
            return json.load(f, object_pairs_hook=no_repeats)
    except (OSError, ValueError, RecursionError) as e:
        raise CannotCheck(f"can't read {path}: {type(e).__name__}") from None


def names_in(data, path):
    """Names from {"tools": [...]}, {"result": {"tools": [...]}}, or a plain list of tools."""
    if isinstance(data, dict):
        data = data["result"] if isinstance(data.get("result"), dict) else data
        if data.get("nextCursor"):
            raise CannotCheck(f"{path} is only one page of the list (it has a nextCursor)")
        data = data.get("tools")
    names = [(t.get("function") if isinstance(t.get("function"), dict) else t).get("name") if isinstance(t, dict) else None
             for t in data] if isinstance(data, list) else []
    if not names or not all(isinstance(n, str) and n for n in names):
        raise CannotCheck(f"{path} has no list of tools with names in it")
    return names


async def ask(spec):
    from mcp import ClientSession, StdioServerParameters, stdio_client, types
    from mcp.client.streamable_http import streamable_http_client
    from mcp.shared._httpx_utils import create_mcp_http_client
    fill = os.path.expandvars
    if "command" in spec:
        env = {k: fill(str(v)) for k, v in (spec.get("env") or {}).items()}
        streams = stdio_client(StdioServerParameters(command=fill(spec["command"]), args=[fill(a) for a in spec.get("args") or []], env=env))
    else:
        headers = {k: fill(str(v)) for k, v in (spec.get("headers") or {}).items()}
        streams = streamable_http_client(fill(spec["url"]), http_client=create_mcp_http_client(headers=headers))
    async with streams as s, ClientSession(*s[:2]) as session:
        await session.initialize()
        names, cursor = [], None
        while True:
            page = await session.list_tools(params=types.PaginatedRequestParams(cursor=cursor))
            names += [t.name for t in page.tools]
            cursor = page.next_cursor
            if not cursor:
                return names
            if len(names) > MAX_TOOLS or not page.tools:
                raise CannotCheck("the list didn't end")


def from_config(path, timeout):
    config = read_json(path)
    specs = (config.get("mcpServers") or config.get("servers")) if isinstance(config, dict) else None
    if not isinstance(specs, dict):
        raise CannotCheck(f"{path} has no mcpServers")
    out = {}
    for name, spec in specs.items():
        try:
            out[name] = asyncio.run(asyncio.wait_for(ask(spec), timeout))
        except ImportError:
            raise CannotCheck("--config needs the mcp package") from None
        except BaseException as e:  # no details: they can hold a key from your config
            if isinstance(e, KeyboardInterrupt):
                raise
            raise CannotCheck(f"server {name!r} didn't give me its tools: {type(e).__name__}") from None
    return out


def main():
    p = argparse.ArgumentParser(description="Find agent tools that share a name.")
    p.add_argument("files", nargs="*", metavar="server=file.json")
    p.add_argument("--config")
    p.add_argument("--prefix")
    p.add_argument("--limit", type=int, default=64)
    p.add_argument("--timeout", type=float, default=30)
    p.add_argument("--csv")
    a = p.parse_args()
    try:
        if a.prefix and "{tool}" not in a.prefix:
            raise CannotCheck("--prefix needs {tool} in it")
        servers = from_config(a.config, a.timeout) if a.config else {}
        for item in a.files:
            name, _, path = item.rpartition("=")
            name = name or os.path.splitext(os.path.basename(path))[0]
            if name in servers:
                raise CannotCheck(f"two servers are called {name!r} here, use name=file.json")
            servers[name] = names_in(read_json(path), path)
        if not any(servers.values()):
            raise CannotCheck("no tools to check, give me files or --config")
        used = problems(servers, a.prefix or "{tool}", a.limit)
        preview = [] if a.prefix else problems(servers, "{server}_{tool}", a.limit)
    except CannotCheck as e:
        print("COULD NOT CHECK: " + ascii(str(e))[1:-1][:300])
        return 2
    print(f"{sum(map(len, servers.values()))} tools from {len(servers)} servers, names as {a.prefix or '{tool}'}")
    for title, found in ((None, used), ("If you add the prefix {server}_{tool}:", preview)):
        if title and found:
            print(title)
        for problem in found[:MAX_LINES]:
            print("  " + line(*problem, a.limit))
        if len(found) > MAX_LINES:
            print(f"  and {len(found) - MAX_LINES} more")
    if a.csv:
        with open(a.csv, "w", newline="", encoding="utf-8", errors="backslashreplace") as f:
            w = csv.writer(f)
            w.writerow(["checked_as", "problem", "names", "where"])
            for style, found in ((a.prefix or "{tool}", used), ("{server}_{tool}", preview)):
                w.writerows([style, kind, " | ".join(n), " | ".join(s)] for kind, n, s in found)
    bad = any(kind != "ALMOST" for kind, *_ in used)
    print("STOP" if bad else "OK")
    return int(bad)


if __name__ == "__main__":
    sys.exit(main())
