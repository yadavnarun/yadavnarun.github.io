#!/usr/bin/env python3
"""What does an AI agent still keep after you delete a customer?

    python agent-erasure-probe.py                     run every test you have the library for
    python agent-erasure-probe.py scan FOLDER MARKER  look for a marker in your own files

The tests plant a random marker word in a made-up chat, delete the chat with each library's
own method, and look for the marker again in memory and in the raw database files. Model
replies are fakes inside this file. The only network traffic is one test that talks to a
throwaway server on 127.0.0.1. Everything is written to a temp folder that is removed.

`scan` reads every file in a folder, .gz files included. To use it, chat with your own
test agent, mention the marker, delete that customer, then scan the data, log and backup
folders. It exits with 1 if it finds something or can't read a file or folder. It can't see
text that is encrypted, compressed in some other way, or turned into an embedding. A database
can also split a long text in the middle of the marker, so put it in several messages.

Libraries, any subset: langgraph, openai-agents, pydantic-ai-slim. Python 3.10+.
"""
import asyncio
import gzip
import importlib.util
import json
import os
import secrets
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import zlib
from contextlib import closing
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

# nothing from these runs leaves the machine. The V2 name wins over the other one, so set both
os.environ["LANGSMITH_TRACING"] = os.environ["LANGSMITH_TRACING_V2"] = "false"
MARK = "ZQ" + secrets.token_hex(8)
CHAT = ["Hi, where is my order?", f"My door code is {MARK}, please pass it on.", "Thanks, bye."]


def show(title, *rows):
    print(f"\n{title}")
    for name, value in rows:
        print(f"  {name:<58}{value}")


# ---------------------------------------------------------------- scan a folder
def hits(path, needle, block=1 << 20):
    """How often `needle` is in a file, read in blocks so that big files are fine."""
    opener = gzip.open if path.suffix == ".gz" else open
    count, tail = 0, b""
    with opener(path, "rb") as f:
        while chunk := f.read(block):
            data = tail + chunk
            count += data.count(needle)
            tail = data[-(len(needle) - 1):]
    return count


def scan(folder, marker):
    if len(marker) < 8:
        sys.exit("use a marker of 8 characters or more, so it can't be there by accident")
    if not Path(folder).is_dir():
        sys.exit(f"{folder} is not a folder")
    found, unread, seen, paths = {}, [], 0, []
    for root, dirs, names in os.walk(folder, onerror=lambda e: unread.append(str(e))):
        paths += [Path(root, n) for n in names]
        unread += [f"{Path(root, d)}: a link to another folder, scan that one too"
                   for d in dirs if Path(root, d).is_symlink()]
    for path in sorted(paths):
        if not path.is_file():
            continue
        seen += 1
        try:
            n = hits(path, marker.encode())
        except (OSError, EOFError, zlib.error) as e:
            unread.append(f"{path}: {e}")
            continue
        if n:
            found[str(path.relative_to(folder))] = n
    return found, unread, seen


# ---------------------------------------------------------------- LangGraph
def test_langgraph():
    from langchain_core.messages import AIMessage, RemoveMessage
    from langgraph.checkpoint.memory import InMemorySaver
    from langgraph.graph import START, MessagesState, StateGraph
    from langgraph.graph.message import REMOVE_ALL_MESSAGES
    from langgraph.store.memory import InMemoryStore

    class State(MessagesState):
        summary: str

    def build():
        saver = InMemorySaver()
        store = InMemoryStore(index={"dims": 4, "embed": lambda t: [[1.0, 0, 0, 0]] * len(t)})

        def reply(state):
            text = state["messages"][-1].content
            if "door code" in text:     # what a "remember this" step does
                store.put(("customer", "42"), "note", {"text": text})
                return {"messages": [AIMessage("Noted.")], "summary": f"Customer said: {text}"}
            return {"messages": [AIMessage("Sure.")]}

        g = StateGraph(State)
        g.add_node("reply", reply)
        g.add_edge(START, "reply")
        graph = g.compile(checkpointer=saver, store=store)
        for text in CHAT:
            graph.invoke({"messages": [("user", text)]}, config("chat-1"))
        graph.invoke({"messages": [("user", CHAT[1])]}, config("chat-2"))
        return graph, saver, store

    def config(thread):
        return {"configurable": {"thread_id": thread}}

    def look(graph, saver, store, thread="chat-1"):
        now = graph.get_state(config(thread)).values
        old = [s for s in graph.get_state_history(config(thread))
               if MARK in str(s.values.get("messages"))]
        needle = MARK.encode()
        stored = sum(needle in b[1] for k, b in saver.blobs.items() if k[0] == thread)
        stored += sum(needle in w[2][1] for k, ws in saver.writes.items() if k[0] == thread
                      for w in ws.values())
        return (("marker in the current messages", MARK in str(now.get("messages"))),
                ("marker in the current summary", MARK in str(now.get("summary"))),
                ("old checkpoints that still show it", len(old)),
                ("stored values that contain it", stored),
                ("same customer's other chat (chat-2) still has it",
                 MARK in str(graph.get_state(config("chat-2")).values)),
                ("long-term store still has it",
                 any(MARK in str(i.value) for i in store.search(("customer", "42")))),
                ("vectors in the long-term store", sum(map(len, store._vectors.values()))))

    app = build()
    show("LangGraph, before", *look(*app))
    app[0].update_state(config("chat-1"), {"messages": [RemoveMessage(REMOVE_ALL_MESSAGES)]})
    show("LangGraph, after RemoveMessage(REMOVE_ALL_MESSAGES)", *look(*app))
    app[1].delete_thread("chat-1")
    show("LangGraph, after delete_thread('chat-1')", *look(*app))
    app[1].delete_thread("chat-2")
    app[2].delete(("customer", "42"), "note")
    show("LangGraph, after delete_thread('chat-2') and store.delete()", *look(*app))


# ---------------------------------------------------------------- OpenAI Agents SDK
def raw(path):
    """Count the marker in a database file from another process.

    Opening and closing a SQLite file here would drop the locks SQLite holds on it.
    """
    if not Path(path).exists():
        return "no file"
    code = "import sys; print(open(sys.argv[1], 'rb').read().count(sys.argv[2].encode()))"
    return int(subprocess.check_output([sys.executable, "-I", "-c", code, str(path), MARK]))


def files(db):
    return (("marker in the database file", raw(db)), ("marker in the -wal file", raw(f"{db}-wal")))


def vacuum(db):
    with closing(sqlite3.connect(db)) as c:
        c.execute("VACUUM")
        busy, *_ = c.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
        if busy:
            sys.exit("another connection is busy, the old pages may still be in the -wal file")


def agents_parts():
    import agents
    from agents.tracing import TracingProcessor
    from openai.types.responses import ResponseOutputMessage, ResponseOutputText

    class FakeModel(agents.Model):
        async def get_response(self, *a, **k):
            text = ResponseOutputText(type="output_text", text="Noted.", annotations=[])
            return agents.ModelResponse(output=[ResponseOutputMessage(
                id="msg_1", type="message", role="assistant", status="completed",
                content=[text])], usage=agents.Usage(), response_id=None)

        def stream_response(self, *a, **k):
            raise NotImplementedError

    class ToFile(TracingProcessor):
        """A trace log you keep yourself. Replaces the exporter that sends to OpenAI."""
        path = None

        def on_span_end(self, span):
            if self.path:
                with open(self.path, "a") as f:
                    f.write(json.dumps(span.export()) + "\n")

        on_trace_start = on_trace_end = on_span_start = lambda self, _: None
        shutdown = force_flush = lambda self: None

    tracer = ToFile()
    agents.set_trace_processors([tracer])
    return agents, FakeModel, tracer


async def test_agents(folder):
    agents, FakeModel, _ = agents_parts()

    async def chats(cls, db, setting=None, texts=CHAT):
        class Session(cls):
            @staticmethod
            def _configure_connection(conn):
                cls._configure_connection(conn)
                if setting:
                    conn.execute(f"PRAGMA secure_delete={setting}")
        for n in range(20):             # other customers, so the file isn't empty
            other = Session(f"other-{n}", db)
            await other.add_items([{"role": "user", "content": f"Question {n}. " * 20}] * 10)
            other.close()
        session = Session("customer-42", db)
        agent = agents.Agent(name="Support", model=FakeModel())
        for text in texts:
            await agents.Runner.run(agent, text, session=session)
        return session

    async def after(title, session, db):
        show(title, ("messages the library returns", len(await session.get_items())), *files(db))

    with closing(sqlite3.connect(":memory:")) as c:
        built = c.execute("PRAGMA secure_delete").fetchone()[0]
    show("SQLite in this Python", ("version", sqlite3.sqlite_version),
         ("secure_delete (0 off, 1 on, 2 fast)", built))

    db = folder / "chats.db"
    s = await chats(agents.SQLiteSession, db)
    await after("OpenAI Agents SDK, SQLiteSession, before", s, db)
    await s.clear_session()
    await after("after clear_session(), app still running", s, db)
    s.close()
    show("after clear_session(), app stopped", *files(db))
    vacuum(db)
    show("after VACUUM and a checkpoint", *files(db))

    db = folder / "pop.db"
    s = await chats(agents.SQLiteSession, db)
    while await s.pop_item():
        pass
    await after("SQLiteSession, pop_item() until empty", s, db)
    s.close()
    show("the same, app stopped", *files(db))

    long = [CHAT[0], "Here is the whole story. " * 800 + CHAT[1], CHAT[2]]     # 20 KB
    rows = []
    for setting in ("OFF", "FAST", "ON"):
        for name, texts in (("short message", CHAT), ("20 KB message", long)):
            db = folder / f"{setting}-{len(texts[1])}.db"
            s = await chats(agents.SQLiteSession, db, setting, texts)
            await s.clear_session()
            wal = raw(f"{db}-wal")
            s.close()
            rows.append((f"secure_delete={setting}, {name}", f"-wal while running {wal}, database after {raw(db)}"))
    show("clear_session() by SQLite setting, times the marker is found", *rows)

    try:
        from agents.extensions.memory import AdvancedSQLiteSession
    except ImportError:
        return
    db = folder / "advanced.db"
    s = AdvancedSQLiteSession(session_id=MARK, db_path=db, create_tables=True)
    await s.add_items([{"role": "user", "content": "hi"}])
    await s.clear_session()
    s.close()
    with closing(sqlite3.connect(db)) as c:
        tables = [t for (t,) in c.execute("SELECT name FROM sqlite_master WHERE type='table'")]
        left = [t for t in tables if any(MARK in map(str, r) for r in c.execute(f"SELECT * FROM {t}"))]
    show("AdvancedSQLiteSession, marker used as the session ID, after clear_session()",
         ("tables that still have a row with it", ", ".join(left) or "none"))


async def test_conversations():
    """Which requests does clear_session() send when OpenAI holds the history?"""
    import agents
    from openai import AsyncOpenAI
    calls = []

    class Fake(BaseHTTPRequestHandler):
        def do_DELETE(self):
            calls.append(f"{self.command} {self.path}")
            body = b'{"id": "conv_1", "object": "conversation.deleted", "deleted": true}'
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

    server = HTTPServer(("127.0.0.1", 0), Fake)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    client = AsyncOpenAI(api_key="dummy", base_url=f"http://127.0.0.1:{server.server_port}/v1")
    await agents.OpenAIConversationsSession(conversation_id="conv_1", openai_client=client).clear_session()
    await client.close()
    server.shutdown()
    show("OpenAIConversationsSession.clear_session(), requests sent",
         *[(c, "") for c in calls], ("total", len(calls)))


# ---------------------------------------------------------------- Pydantic AI
async def test_pydantic_ai():
    from pydantic_ai import Agent
    from pydantic_ai.capabilities import ProcessHistory
    from pydantic_ai.conversation import Conversation
    from pydantic_ai.conversation_store import InMemoryConversationStore
    from pydantic_ai.models.function import FunctionModel
    from pydantic_ai.messages import ModelResponse, TextPart

    sent = []

    def fake(messages, info):
        sent.append(MARK in str(messages))
        return ModelResponse(parts=[TextPart("Noted.")])

    def forget(messages):
        return [m for m in messages if MARK not in str(m)]

    async def run(agent, store, text):
        chat = await store.load("chat-1") or Conversation(conversation_id="chat-1")
        await store.save(await agent.run(text, conversation=chat))

    def look(store):
        return ("stored messages that contain it",
                sum(MARK in str(e.message) for e in store._entries.values()))

    store = InMemoryConversationStore()
    plain = Agent(FunctionModel(fake))
    for text in CHAT:
        await run(plain, store, text)
    show("Pydantic AI, InMemoryConversationStore, before", look(store))
    sent.clear()
    await run(Agent(FunctionModel(fake), capabilities=[ProcessHistory(forget)]), store, "Hello again")
    show("after a run with a history processor that drops it",
         ("the model still gets it", any(sent)), look(store))
    await store.fork("chat-1", new_conversation_id="chat-1-copy")
    await store.delete("chat-1")
    show("after store.delete('chat-1'), with a fork of it around",
         ("chat-1 still loads", await store.load("chat-1") is not None), look(store))
    await store.delete("chat-1-copy")
    show("after deleting the fork too", look(store))


# ---------------------------------------------------------------- one small app, end to end
async def test_whole_app(folder):
    """A chat database, a log, a trace file and last night's backup. Then a deletion request."""
    agents, FakeModel, tracer = agents_parts()
    app = folder / "app"
    app.mkdir()
    db, tracer.path = app / "chats.db", app / "traces.jsonl"

    @agents.function_tool
    def save_note(note: str) -> str:
        """Save a delivery note."""
        with open(app / "app.log", "a") as f:
            f.write(f"INFO saved note: {note}\n")
        return "saved"

    class CallsTool(FakeModel):
        async def get_response(self, *a, **k):
            from openai.types.responses import ResponseFunctionToolCall
            items = k["input"] if "input" in k else a[1]
            if "door code" in str(items[-1]):
                call = ResponseFunctionToolCall(type="function_call", call_id="call_1",
                                                name="save_note", arguments=json.dumps({"note": CHAT[1]}))
                return agents.ModelResponse(output=[call], usage=agents.Usage(), response_id=None)
            return await super().get_response()

    session = agents.SQLiteSession("customer-42", db)
    agent = agents.Agent(name="Support", model=CallsTool(), tools=[save_note])
    for text in CHAT:
        await agents.Runner.run(agent, text, session=session)
    with closing(sqlite3.connect(db)) as src, closing(sqlite3.connect(app / "backup.db")) as dst:
        src.backup(dst)
    await session.clear_session()
    session.close()
    vacuum(db)
    tracer.path = None
    found, unread, seen = scan(app, MARK)
    show(f"One small app, after clear_session() and VACUUM: {seen} files",
         *[(p.name, f"marker {found[p.name]}x" if p.name in found else "clean")
           for p in sorted(app.iterdir())], *[(u, "UNREADABLE") for u in unread])


def main():
    if sys.argv[1:2] == ["scan"]:
        if len(sys.argv) != 4:
            sys.exit("usage: agent-erasure-probe.py scan FOLDER MARKER")
        found, unread, seen = scan(sys.argv[2], sys.argv[3])
        for name, n in found.items():
            print(f"FOUND {n}x  {name}")
        for line in unread:
            print(f"COULD NOT READ  {line}")
        if not seen:
            sys.exit("no files in there, so this checked nothing")
        print(f"{seen} files, {len(found)} with the marker, {len(unread)} unreadable")
        sys.exit(1 if found or unread else 0)
    if len(sys.argv) > 1:
        sys.exit(__doc__)
    folder = Path(tempfile.mkdtemp(prefix="erasure-probe-"))
    has = importlib.util.find_spec
    try:
        if has("langgraph"):
            test_langgraph()
        if has("agents"):
            asyncio.run(test_agents(folder))
            asyncio.run(test_conversations())
            asyncio.run(test_whole_app(folder))
        if has("pydantic_ai"):
            asyncio.run(test_pydantic_ai())
        if not any(map(has, ("langgraph", "agents", "pydantic_ai"))):
            sys.exit("none of the three libraries is installed")
    finally:
        shutil.rmtree(folder, ignore_errors=True)


if __name__ == "__main__":
    main()
