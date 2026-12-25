#!/usr/bin/env python3
"""Find the calls and settings in a codebase that keep customer data at an AI provider,
even when the account has zero data retention (ZDR).

    python3 zdr_grep.py path/to/repo      scan it
    python3 zdr_grep.py --loose repo      also show generic calls in files that name no provider
    python3 zdr_grep.py --selftest        run it on made-up files, hits and lookalikes

Covers Anthropic, Google (Gemini API and Google Cloud), Mistral and OpenAI, from their docs
as read on 2026-12-25. Those pages change, so check the date.

STORES   the provider's docs put this outside ZDR, or say it keeps data
SETTING  one setting decides, and this code doesn't send the safe one (or the script can't see it)

Exit code: 0 nothing found, 1 something found, 2 nothing found but the scan wasn't complete
(no files to read, a language it can't read, a limit). It knows Python and JavaScript calls and
plain HTTP addresses. It can't see settings in a console, values built at runtime, or calls made
inside a library like LangChain. It skips itself, links and the folders in SKIP below (build,
vendor and so on). "Nothing found" means these patterns weren't there.
Standard library only, Python 3.9+. Sends nothing anywhere.
"""
import argparse
import itertools
import os
import re
import sys
import tempfile

CODE = {".py", ".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".mts", ".cts", ".sh", ".json", ".yaml", ".yml", ".toml"}
HASH = {".py", ".sh", ".yaml", ".yml", ".toml"}
UNREAD = {".ipynb", ".go", ".java", ".kt", ".cs", ".rb", ".php", ".rs", ".swift", ".vue", ".svelte"}
SKIP = {".git", "node_modules", "venv", ".venv", "env", "__pycache__", "dist", "build",
        "site-packages", "vendor", ".next"}
MAX_BYTES, MAX_FILES, MAX_HITS, MAX_CALL = 1_000_000, 20_000, 500, 20_000

# A file has to name the provider before a generic call like files.create() counts.
NAMES = {
    "Anthropic": r"(?:import|from)\s+anthropic\b|@anthropic-ai/sdk|langchain_anthropic"
                 r"|\b(?:Async)?Anthropic\(|api\.anthropic\.com",
    "Google": r"google\.genai|google\s+import\s+genai|@google/genai|google\.golang\.org/genai"
              r"|langchain_google|generativelanguage\.googleapis\.com|aiplatform\.googleapis\.com",
    "Mistral": r"(?:import|from)\s+mistralai\b|@mistralai/|langchain_mistralai|api\.mistral\.ai",
    "OpenAI": r"(?:import|from)\s+openai\b|from\s+[\"']openai[\"']|require\([\"']openai[\"']\)"
              r"|openai-go|langchain_openai|\b(?:Async)?OpenAI\(|api\.openai\.com",
}

RAW = r"(?:with_\w+\.)?"          # client.files.with_raw_response.create(...)
TYPE = r"[\"']?\btype[\"']?\s*[:=]\s*[\"']"
OFF = r"[\"']?\bstore[\"']?\s*[:=]\s*(?:[\w.]+\()?false\b"
DIRECT = r"allowed_callers[\"']?\s*[:=]\s*\[\s*[\"']direct[\"']\s*,?\s*\]"

# provider, level, what, pattern, safe (a pattern that clears the call or tool), what to do
RULES = [
    ("Anthropic", "STORES", "files", r"\bfiles\." + RAW + r"upload\(|api\.anthropic\.com/v1/files", None,
     "send the content inline, or delete the file yourself"),
    ("Anthropic", "STORES", "batch", r"\bbatches\." + RAW + r"create\(|/v1/messages/batches", None,
     "use /v1/messages, or delete the batch after you have the results"),
    ("Anthropic", "STORES", "code execution", r"[\"']code_execution_20\d{6}[\"']", None,
     "run the code in your own sandbox"),
    ("Anthropic", "SETTING", "web search or fetch", r"[\"']web_(?:search|fetch)_20(?!250)\d{6}[\"']", DIRECT,
     'add "allowed_callers": ["direct"] to the tool'),
    ("Anthropic", "STORES", "MCP connector", r"[\"']?\bmcp_servers[\"']?\s*[:=]", None,
     "connect to the MCP server from your own code"),
    ("Anthropic", "STORES", "message thread", r"\bmessages\.thread\(|[\"']?\bthread[\"']?\s*[:=]\s*\{\s*[\"']?type[\"']?\s*:\s*[\"'](?:create|continue)[\"']", None,
     "in memory for up to an hour. Send the full conversation instead"),
    ("Anthropic", "STORES", "managed agent", r"\bbeta\.(?:sessions|agents)\." + RAW + r"create\(|api\.anthropic\.com/v1/(?:sessions|agents)", None,
     "delete sessions, self-host, or run the loop yourself"),
    ("Google", "STORES", "files", r"\bfiles\." + RAW + r"upload\(|googleapis\.com/upload/v1\w*/files", None,
     "send the content inline, or delete the file yourself"),
    ("Google", "SETTING", "batch", r"\bbatches\.create\(|:batchGenerateContent\b", None,
     "Gemini API: store goes inside each request, or turn logging off for the project"),
    ("Google", "STORES", "search or maps grounding", r"\b[Gg]oogle_?(?:[Ss]earch(?:_?[Rr]etrieval)?|[Mm]aps)[\"']?\s*[:=(]|" + TYPE + r"google_(?:search|maps)[\"']", None,
     "no off switch. On Google Cloud there is Web Grounding for Enterprise"),
    ("Google", "SETTING", "stored conversation", r"\binteractions\.create\(|/interactions[\"'\s]", OFF,
     "send store=False"),
    ("Google", "SETTING", "request log", r"\b(?:generate_content(?:_stream)?|generateContent(?:Stream)?|chats\.create)\(|:(?:g|streamG)enerateContent\b", OFF,
     "Gemini API projects from 2026-10-26 on store by default: send store=False (not a setting on Google Cloud)"),
    ("Google", "STORES", "explicit cache", r"\bcaches\.create\(|[\"']?\bcached_?[cC]ontent[\"']?\s*[:=]", None,
     "leave cached_content out"),
    ("Google", "STORES", "voice session resumption", r"\bsession_?[rR]esumption[\"']?\s*[:=]|\bSessionResumptionConfig\(", None,
     "don't configure session resumption"),
    ("Mistral", "STORES", "files", r"\bfiles\.upload\(|api\.mistral\.ai/v1/files", None,
     "send the content inline, or delete the file yourself"),
    ("Mistral", "STORES", "batch", r"\bbatch\.jobs\.create\(|api\.mistral\.ai/v1/batch", None,
     "use the normal endpoint"),
    ("Mistral", "STORES", "agent", r"\bagents\.create\(|api\.mistral\.ai/v1/agents", None,
     "run the loop yourself on chat completions"),
    ("Mistral", "SETTING", "stored conversation", r"\bconversations\.(?:start|append|restart)(?:_stream|Stream)?\(|api\.mistral\.ai/v1/conversations", OFF,
     "send store=False. The Conversations API is still outside ZDR"),
    ("OpenAI", "STORES", "files", r"\bfiles\." + RAW + r"create\(|\buploads\.create\(|api\.openai\.com/v1/(?:files|uploads)", None,
     "send the content inline, or set expires_after and delete it"),
    ("OpenAI", "STORES", "batch", r"\bbatches\." + RAW + r"create\(|api\.openai\.com/v1/batches", None,
     "use the normal endpoint, or set output_expires_after and delete the files"),
    ("OpenAI", "STORES", "vector store", r"\bvector_?[sS]tores\.(?:\w+\.){0,2}(?:create|upload)\w*\(|api\.openai\.com/v1/vector_stores", None,
     "keep the index on your side, or delete it"),
    ("OpenAI", "STORES", "stored conversation", r"\bconversations\." + RAW + r"create\(|\bbeta\.(?:threads|assistants)\.|api\.openai\.com/v1/(?:conversations|threads|assistants)", None,
     "keep the history yourself and use the Responses API"),
    ("OpenAI", "STORES", "managed agent", r"\bbeta\.agents\.|api\.openai\.com/v1/agents", None,
     "set expires_after and delete sessions, or run the loop yourself"),
    ("OpenAI", "STORES", "background mode", r"[\"']?\bbackground[\"']?\s*[:=]\s*[Tt]rue\b", None,
     "leave background off"),
    ("OpenAI", "STORES", "code container", TYPE + r"(?:code_interpreter|shell)[\"']|\bcontainers\." + RAW + r"create\(", TYPE + r"local[\"']",
     "temporary. Delete the container when you're done"),
    ("OpenAI", "STORES", "remote MCP", TYPE + r"mcp[\"']", None,
     "the MCP server's own retention applies: ask who runs it"),
    ("OpenAI", "SETTING", "stored response", r"\bresponses\." + RAW + r"(?:create|stream|parse)\(|api\.openai\.com/v1/responses", OFF,
     "ZDR forces store to false. Send store=False too, so a wrong key doesn't store"),
    ("OpenAI", "SETTING", "stored completion or call", r"[\"']?\bstore[\"']?\s*[:=]\s*[Tt]rue\b", None,
     "ZDR ignores this. Any other project stores it"),
]
RULES = [r[:3] + (re.compile(r[3]), re.compile(r[4], re.I) if r[4] else None, r[5]) for r in RULES]
NAMES = {k: re.compile(v) for k, v in NAMES.items()}


def blank(text, ext):
    """Replace comments and Python docstrings with spaces. Strings stay: tool names live there."""
    out, i, n = list(text), 0, len(text)
    line_mark = "#" if ext in HASH else "//"
    if ext == ".json":
        return text

    def wipe(a, b):
        for k in range(a, b):
            if out[k] != "\n":
                out[k] = " "

    while i < n:
        c = text[i]
        if text.startswith(line_mark, i):
            end = text.find("\n", i)
            end = n if end < 0 else end
            wipe(i, end)
            i = end
        elif line_mark == "//" and text.startswith("/*", i):
            end = text.find("*/", i + 2)
            end = n if end < 0 else end + 2
            wipe(i, end)
            i = end
        elif ext == ".py" and text[i:i + 3] in ('"""', "'''"):
            end = text.find(text[i:i + 3], i + 3)
            end = n if end < 0 else end + 3
            line = text.rfind("\n", max(0, i - 200), i)      # look back 200 characters at most
            if (line >= 0 or i <= 200) and not text[line + 1:i].strip(" \trRuU"):
                wipe(i, end)        # it starts its line: a docstring, not an argument
            i = end
        elif c in "\"'" or (c == "`" and line_mark == "//"):
            i += 1
            while i < n and text[i] != c and (c == "`" or text[i] != "\n"):
                i += 2 if text[i] == "\\" else 1
            i += 1
        else:
            i += 1
    return "".join(out)


def close(text, start):
    """End of the bracket that opens at `start`, or a cap. Skips brackets inside strings."""
    depth, i, end, quote = 0, start, min(len(text), start + MAX_CALL), ""
    while i < end:
        c = text[i]
        if quote:
            if c == "\\":
                i += 1
            elif c == quote or (c == "\n" and quote != "`"):
                quote = ""
        elif c in "\"'`":
            quote = c
        elif c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
            if depth <= 0:
                return i + 1
        i += 1
    return end


def around(text, m):
    """The code a setting could sit in: the call's brackets, or the {...} or (...) around a tool name."""
    if m.group().endswith("("):
        return text[m.end() - 1:close(text, m.end() - 1)]
    depth, i = 0, m.start()
    stop = max(0, i - MAX_CALL)
    while i > stop:
        i -= 1
        if text[i] in ")]}":
            depth += 1
        elif text[i] in "([{":
            if depth == 0:
                return text[i:close(text, i)]
            depth -= 1
    after = text[m.end():m.end() + 300]         # no bracket, like curl: stop at the next call
    following = m.re.search(after)
    return m.group() + after[:following.start() if following else None]


def scan_text(text, ext, loose=False):
    """-> (hits, skipped, capped). A hit is (line, provider, level, what, advice)."""
    code = blank(text, ext)
    named = {p for p, rx in NAMES.items() if rx.search(code)}
    hits, skipped, capped = {}, set(), False
    for provider, level, what, rx, safe, advice in RULES:
        if provider not in named and (named or not loose):
            for m in itertools.islice(rx.finditer(code), 0 if named else MAX_HITS):
                skipped.add(code.count("\n", 0, m.start()) + 1)
            continue
        for n, m in enumerate(rx.finditer(code)):
            if n >= MAX_HITS:
                capped = True
                break
            if safe and safe.search(around(code, m)):
                continue
            hits.setdefault((code.count("\n", 0, m.start()) + 1, provider, what), (level, advice))
    return [(ln, p, lv, w, a) for (ln, p, w), (lv, a) in sorted(hits.items())], skipped, capped


def scan(root, loose=False):
    hits, read, skipped, problems, unread = [], 0, [], [], {}
    if os.path.isfile(root):
        paths = [root]
    else:
        paths = (os.path.join(d, f) for d, subs, files in os.walk(root)
                 for f in (subs.__setitem__(slice(None), sorted(s for s in subs if s not in SKIP)), sorted(files))[1])
    for path in paths:
        ext = os.path.splitext(path)[1].lower()
        if ext in UNREAD:
            unread[ext] = unread.get(ext, 0) + 1
        if ext not in CODE or os.path.islink(path) or os.path.realpath(path) == os.path.realpath(__file__):
            continue
        if read >= MAX_FILES or len(hits) >= MAX_HITS:
            problems.append(f"stopped at {read} files and {len(hits)} hits: scan a smaller folder")
            break
        try:
            if os.path.getsize(path) > MAX_BYTES:
                problems.append(f"not read, over 1 MB: {path}")
                continue
            with open(path, encoding="utf-8", errors="replace") as f:
                text = f.read()
        except OSError as e:
            problems.append(f"not read, {e.strerror}: {path}")
            continue
        read += 1
        found, skip, capped = scan_text(text, ext, loose)
        if capped:
            problems.append(f"over {MAX_HITS} matches of one kind, only the first were checked: {path}")
        name = os.path.relpath(path, root) if os.path.isdir(root) else path
        hits += [(name,) + h for h in found]
        skipped += [f"{name}:{ln}" for ln in sorted(skip)]
    for ext, n in sorted(unread.items()):
        problems.append(f"{n} {ext} files not read: this script doesn't know that language")
    return hits, read, skipped, problems


def report(root, loose):
    hits, read, skipped, problems = scan(root, loose)
    for name, ln, provider, level, what, advice in hits:
        print(f"{level:<8}{name}:{ln}  {provider}, {what}\n        {advice}")
    for p in problems:
        print("PROBLEM ", p)
    if skipped:
        print(f"{len(skipped)} generic calls in files that name no provider, --loose shows them: {', '.join(skipped[:5])}")
    print(f"{read} files read, {len(hits)} found" if read else "no files to read here, so this checked nothing")
    return 1 if hits else 2 if problems or not read else 0


# Made-up files. A line that must be found ends with HIT and what it is. Everything else must stay quiet.
FIXTURES = {
    "claude.py": '''
import anthropic
client = anthropic.Anthropic()
f = client.beta.files.upload(file=open("contract.pdf", "rb"))  # HIT files
client.messages.batches.create(requests=reqs)  # HIT batch
client.messages.create(model=M, messages=msgs, tools=[
    {"type": "web_search_20260209", "name": "web_search"},  # HIT web search or fetch
    {"type": "web_fetch_20260318", "name": "web_fetch"},  # HIT web search or fetch
    {"type": "code_execution_20260120", "name": "code_execution"},  # HIT code execution
])
client.beta.messages.create(model=M, messages=msgs, mcp_servers=[{"type": "url", "url": U}])  # HIT MCP connector
t = client.beta.messages.thread(model=M)  # HIT message thread
s = client.beta.sessions.create(agent=A, environment_id=E)  # HIT managed agent
''',
    "claude_ok.py": '''
"""Never call client.beta.files.upload() or client.messages.batches.create() here."""
import anthropic
client = anthropic.Anthropic()
# client.beta.files.upload(file=f)
client.messages.create(model=M, messages=msgs, tools=[
    {"type": "web_search_20250305", "name": "web_search"},
    {"type": "web_search_20260209", "name": "web_search",
     "allowed_callers": ["direct"]},
    {"type": "bash_20250124", "name": "bash"},
])
batches.append(row)
thread = {"name": "worker"}
session = requests.Session()
''',
    "gemini.py": '''
from google import genai
from google.genai import types
client = genai.Client()
client.models.generate_content(model=M, contents=text)  # HIT request log
client.interactions.create(model=M, input=text)  # HIT stored conversation
client.files.upload(file="call.wav")  # HIT files
client.batches.create(model=M, src=rows)  # HIT batch
types.Tool(google_search=types.GoogleSearch())  # HIT search or maps grounding
types.Tool(google_search_retrieval=r)  # HIT search or maps grounding
chat = client.chats.create(model=M)  # HIT request log
client.caches.create(model=M, config=c)  # HIT explicit cache
types.LiveConnectConfig(session_resumption=r)  # HIT voice session resumption
''',
    "gemini_ok.py": '''
from google import genai
from google.genai import types
client = genai.Client()
client.models.generate_content(model=M, contents="store (all) of it", config={"store": False})
client.interactions.create(
    model=M,
    input=text,
    store=False,
)
chat = client.chats.create(model=M, config={"store": False})
types.Tool(enterprise_web_search=types.EnterpriseWebSearch())
google_search_url = "https://example.com"
print(response.usage_metadata.cached_content_token_count)
''',
    "gemini.ts": '''
import { GoogleGenAI } from "@google/genai";
const ai = new GoogleGenAI({});
await ai.models.generateContent({ model, contents });  // HIT request log
await ai.interactions.create({ model, input, store: false });
await ai.live.connect({ model, config: { sessionResumption: {} } });  // HIT voice session resumption
await ai.models.generateContent({ model, contents, config: { tools: [{ googleSearch: {} }], store: false } });  // HIT search or maps grounding
''',
    "mistral.py": '''
from mistralai import Mistral
client = Mistral(api_key=K)
client.files.upload(file=f, purpose="batch")  # HIT files
client.batch.jobs.create(input_files=[i], model=M, endpoint=E)  # HIT batch
client.beta.agents.create(model=M, name="support")  # HIT agent
client.beta.conversations.start(agent_id=a, inputs=text)  # HIT stored conversation
client.beta.conversations.start(agent_id=a, inputs=text, store=False)
client.chat.complete(model=M, messages=msgs)
''',
    "gpt.py": '''
from openai import OpenAI
client = OpenAI()
client.responses.create(model=M, input=text)  # HIT stored response
client.responses.create(model=M, input=text, store=False, background=True)  # HIT background mode
client.files.create(file=f, purpose="user_data")  # HIT files
client.batches.create(input_file_id=i, endpoint=E, completion_window="24h")  # HIT batch
client.vector_stores.create(name="kb")  # HIT vector store
client.vector_stores.files.upload_and_poll(vector_store_id=v, file=f)  # HIT vector store
client.uploads.create(filename="a.pdf", purpose="user_data", bytes=n, mime_type=t)  # HIT files
client.conversations.create()  # HIT stored conversation
client.beta.threads.create()  # HIT stored conversation
client.beta.agents.sessions.create(agent=a)  # HIT managed agent
client.chat.completions.create(model=M, messages=msgs, store=True)  # HIT stored completion or call
client.responses.create(model=M, input=text, store=False, tools=[
    {"type": "mcp", "server_label": "crm", "server_url": U},  # HIT remote MCP
    {"type": "code_interpreter", "container": {"type": "auto"}},  # HIT code container
    {"type": "shell", "environment": {"type": "local"}},
])
''',
    "gpt_ok.ts": '''
import OpenAI from "openai";
const client = new OpenAI();
/* client.files.create({ file }) */
await client.responses.create({ model, input: "a ) in a string", store: false });
await client.chat.completions.create({ model, messages });
localStorage.setItem("store", "true");
const store = createStore(reducer);
''',
    "curl.sh": '''
curl https://api.openai.com/v1/batches -H "Authorization: Bearer $KEY"  # HIT batch
curl https://api.openai.com/v1/chat/completions -H "Authorization: Bearer $KEY"
curl https://api.openai.com/v1/responses -d '{"model": "m", "input": "x"}'  # HIT stored response
curl https://api.openai.com/v1/responses -d '{"model": "m", "input": "x", "store": false}'
curl "https://generativelanguage.googleapis.com/v1beta/models/m:generateContent" -d @body.json  # HIT request log
''',
    # No provider named in these files, so generic calls must not count.
    "drive.py": 'drive.files.create(body=meta)\nstripe.files.create(file=f)\nqueue.batches.create(rows)\n',
    "agents_sdk.py": 'from agents import Agent\nAgent(name="a", mcp_servers=[local_server])\n',
    "settings.json": '{"store": true, "background": true, "type": "shell"}\n',
}


def selftest():
    bad = hit_count = quiet = 0
    with tempfile.TemporaryDirectory() as root:
        for name, body in FIXTURES.items():
            with open(os.path.join(root, name), "w", encoding="utf-8") as f:
                f.write(body)
        got = {(h[0], h[1], h[4]) for h in scan(root)[0]}
    want = set()
    for name, body in FIXTURES.items():
        for ln, line in enumerate(body.split("\n"), 1):
            if "HIT " in line:
                want.add((name, ln, line.split("HIT ")[1].strip()))
                hit_count += 1
            elif line.strip():
                quiet += 1
    for label, items in (("missed", want - got), ("false alarm", got - want)):
        for item in sorted(items):
            bad += 1
            print(label, *item)
    print(f"{hit_count} lines that must be found, {quiet} that must not, {bad} wrong")
    return 1 if bad else 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Find calls that keep customer data at an AI provider.")
    ap.add_argument("path", nargs="?")
    ap.add_argument("--loose", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        sys.exit(selftest())
    if not a.path or not os.path.exists(a.path):
        print("give me a folder or a file that exists")
        sys.exit(2)
    sys.exit(report(a.path, a.loose))
