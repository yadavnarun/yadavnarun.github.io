#!/usr/bin/env python3
"""What does with_structured_output() hand back when the model's reply is bad?

Prints a table for the LangChain versions you have installed. No API key, no real
model: a fake OpenAI and Anthropic server runs on 127.0.0.1 and sends made-up replies.

    python structured_output_none_table.py            the table
    python structured_output_none_table.py --raw      also what include_raw=True shows
    python structured_output_none_table.py --stream   also what .stream() yields
    python structured_output_none_table.py --agent    also create_agent(response_format=...)

Needs langchain-openai and/or langchain-anthropic. If structured_or_raise.py lies in the
same folder, --wrapper runs every case through it too.
"""
import importlib.util
import json
import os
import sys
import threading
import warnings
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import TypedDict

# Nothing in your environment may point these calls at a real service.
for key in list(os.environ):
    if key.upper().startswith(("OPENAI", "ANTHROPIC", "LANG")) or key.upper().endswith("_PROXY"):
        del os.environ[key]
os.environ.update(NO_PROXY="*", LANGSMITH_TRACING="false")
warnings.filterwarnings("ignore")

from pydantic import BaseModel  # noqa: E402


class Invoice(BaseModel):
    """An invoice."""
    customer: str
    total: int


InvoiceDict = {**Invoice.model_json_schema(), "title": "Invoice"}
InvoiceTyped = TypedDict("Invoice", {"customer": str, "total": int})
InvoiceTyped.__doc__ = "An invoice."
SCHEMAS = {"Pydantic": Invoice, "dict": InvoiceDict, "TypedDict": InvoiceTyped}

GOOD = '{"customer": "Ada", "total": 12500}'
SECOND = '{"customer": "Bo", "total": 900}'
PROSE = "I could not find an invoice in this text."
# name: (text, [(tool name, arguments)], why it stopped). JSON methods get the arguments as text.
CASES = {
    "good reply": ("", [("Invoice", GOOD)], "done"),
    "plain text answer": (PROSE, [], "done"),
    "empty answer": ("", [], "done"),
    "refusal": ("I can't help with that.", [], "refusal"),
    "limit hit before the answer": ("", [], "cut"),
    "limit hit inside 12500": ("", [("Invoice", GOOD[:-3])], "cut"),
    "broken JSON": ("", [("Invoice", '{"customer": "Ada", "total": twelve}')], "done"),
    "wrong closing bracket": ("", [("Invoice", GOOD[:-1] + "]")], "done"),
    "wrong tool name": ("", [("InvoiceData", GOOD)], "done"),
    "wrong type": ("", [("Invoice", '{"customer": "Ada", "total": "a lot"}')], "done"),
    "missing field": ("", [("Invoice", '{"customer": "Ada"}')], "done"),
    "two answers in one reply": ("", [("Invoice", GOOD), ("Invoice", SECOND)], "done"),
}
now = {"asked": 0}  # the case and method being tested, read by the server


def reply():
    now["asked"] += 1
    text, calls, stop = CASES["good reply" if now.get("retry_works") and now["asked"] > 1 else now["case"]]
    if now["method"] != "function_calling" and now["case"] != "wrong tool name":
        text, calls = text or "\n".join(args for _, args in calls), []
    return text, calls, stop


def openai_chat(stream):
    text, calls, stop = reply()
    finish = "length" if stop == "cut" else "tool_calls" if calls else "stop"
    tools = [{"index": i, "id": f"c{i}", "type": "function", "function": {"name": n, "arguments": a}}
             for i, (n, a) in enumerate(calls)]
    base = {"id": "x", "created": 0, "model": "fake"}
    said = {"refusal": text} if stop == "refusal" else {"content": text}
    if not stream:
        for t in tools:
            t.pop("index")
        msg = {"role": "assistant", "content": None, "refusal": None, **said}
        if tools:
            msg["tool_calls"] = tools
        return {**base, "object": "chat.completion",
                "choices": [{"index": 0, "finish_reason": finish, "message": msg}],
                "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}}
    deltas = [{"role": "assistant", "content": ""}]
    key, value = next(iter(said.items()))
    deltas += [{key: value[i:i + 6]} for i in range(0, len(value), 6)]
    for t in tools:
        args = t["function"]["arguments"]
        deltas.append({"tool_calls": [{**t, "function": {**t["function"], "arguments": ""}}]})
        deltas += [{"tool_calls": [{"index": t["index"], "function": {"arguments": args[i:i + 6]}}]}
                   for i in range(0, len(args), 6)]
    chunks = [(d, None) for d in deltas] + [({}, finish)]
    return [(None, {**base, "object": "chat.completion.chunk",
                    "choices": [{"index": 0, "delta": d, "finish_reason": f}]}) for d, f in chunks]


def openai_responses(stream):
    text, calls, stop = reply()
    out = []
    if text and stop == "refusal":
        out.append({"type": "message", "id": "m", "role": "assistant", "status": "completed",
                    "content": [{"type": "refusal", "refusal": text}]})
    elif text or not (calls or stop == "cut"):
        out.append({"type": "message", "id": "m", "role": "assistant", "status": "completed",
                    "content": [{"type": "output_text", "text": text, "annotations": []}]})
    out += [{"type": "function_call", "id": f"f{i}", "call_id": f"c{i}", "name": n, "arguments": a,
             "status": "incomplete" if stop == "cut" else "completed"} for i, (n, a) in enumerate(calls)]
    final = {"id": "r", "object": "response", "created_at": 0, "model": "fake", "output": out,
             "status": "incomplete" if stop == "cut" else "completed", "error": None,
             "incomplete_details": {"reason": "max_output_tokens"} if stop == "cut" else None,
             "parallel_tool_calls": False, "tool_choice": "auto", "tools": [], "metadata": {},
             "instructions": None, "temperature": 1, "top_p": 1,
             "text": now["body"].get("text") or {"format": {"type": "text"}},
             "usage": {"input_tokens": 1, "output_tokens": 1, "total_tokens": 2,
                       "input_tokens_details": {"cached_tokens": 0},
                       "output_tokens_details": {"reasoning_tokens": 0}}}
    if not stream:
        return final
    events = [("response.created", {"response": {**final, "output": [], "status": "in_progress",
                                                 "incomplete_details": None}})]
    for i, item in enumerate(out):
        at = {"output_index": i, "item_id": item["id"]}
        if item["type"] == "function_call":
            events.append(("response.output_item.added", {**at, "item": {**item, "arguments": ""}}))
            events += [("response.function_call_arguments.delta", {**at, "delta": item["arguments"][j:j + 6]})
                       for j in range(0, len(item["arguments"]), 6)]
            events.append(("response.function_call_arguments.done",
                           {**at, "name": item["name"], "arguments": item["arguments"]}))
        else:
            part, at = item["content"][0], {**at, "content_index": 0}
            kind = "refusal" if part["type"] == "refusal" else "output_text"
            field = "refusal" if kind == "refusal" else "text"
            events.append(("response.output_item.added", {**at, "item": {**item, "content": []}}))
            events.append(("response.content_part.added", {**at, "part": {**part, field: ""}}))
            events += [(f"response.{kind}.delta", {**at, "delta": part[field][j:j + 6], "logprobs": []})
                       for j in range(0, len(part[field]), 6)]
            events.append((f"response.{kind}.done", {**at, field: part[field], "logprobs": []}))
            events.append(("response.content_part.done", {**at, "part": part}))
        events.append(("response.output_item.done", {**at, "item": item}))
    events.append(("response." + final["status"], {"response": final}))
    return [(name, {"type": name, "sequence_number": n, **data}) for n, (name, data) in enumerate(events)]


def anthropic(stream):
    text, calls, stop = reply()
    reason = {"cut": "max_tokens", "refusal": "refusal"}.get(stop, "tool_use" if calls else "end_turn")
    blocks = [{"type": "text", "text": text}] if text and stop != "refusal" else []
    blocks += [{"type": "tool_use", "id": f"t{i}", "name": n, "input": a} for i, (n, a) in enumerate(calls)]
    msg = {"id": "m", "type": "message", "role": "assistant", "model": "fake", "stop_reason": reason,
           "stop_sequence": None, "usage": {"input_tokens": 1, "output_tokens": 1}}
    if not stream:
        for b in blocks:
            if b["type"] == "tool_use":  # Claude sends an object here, never broken text
                try:
                    b["input"] = json.loads(b["input"])
                except ValueError:  # my guess at a cut call: the finished fields only
                    b["input"] = {"customer": "Ada"}
        return {**msg, "content": blocks}
    events = [("message_start", {"message": {**msg, "content": [], "stop_reason": None}})]
    for i, b in enumerate(blocks):
        key, kind, field = (("text", "text_delta", "text") if b["type"] == "text"
                            else ("input", "input_json_delta", "partial_json"))
        events.append(("content_block_start",
                       {"index": i, "content_block": {**b, key: "" if key == "text" else {}}}))
        events += [("content_block_delta", {"index": i, "delta": {"type": kind, field: b[key][j:j + 6]}})
                   for j in range(0, len(b[key]), 6)]
        events.append(("content_block_stop", {"index": i}))
    events.append(("message_delta", {"delta": {"stop_reason": reason, "stop_sequence": None},
                                     "usage": {"output_tokens": 1}}))
    events.append(("message_stop", {}))
    return [(name, {"type": name, **data}) for name, data in events]


class Fake(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        body = now["body"] = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        api = (anthropic if "/messages" in self.path else
               openai_responses if "/responses" in self.path else openai_chat)
        answer = api(bool(body.get("stream")))
        if isinstance(answer, dict):
            kind, data = "application/json", json.dumps(answer)
        else:
            kind = "text/event-stream"
            data = "".join((f"event: {n}\n" if n else "") + f"data: {json.dumps(d)}\n\n" for n, d in answer)
            data += "data: [DONE]\n\n" if api is openai_chat else ""
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data.encode())))
        self.end_headers()
        self.wfile.write(data.encode())


def show(value):
    if isinstance(value, BaseModel):
        value = value.model_dump()
    return "None" if value is None else json.dumps(value).replace('"', "")


def attempt(run):
    try:
        return run()
    except Exception as e:  # noqa: BLE001  the exception type is the result
        reason = getattr(e, "reason", None)
        return f"raises {type(e).__name__}" + (f" ({reason})" if reason else "")


def last_of(stream):
    seen, error = [], ""
    try:
        for value in stream:
            seen.append(show(value))
    except Exception as e:  # noqa: BLE001
        error = f", then raises {type(e).__name__}"
    return (f"{seen[-1]}" if seen else "yields nothing") + error


def raw_view(out):
    raw, meta = out["raw"], out["raw"].response_metadata
    stop = (meta.get("incomplete_details") or {}).get("reason") or meta.get("finish_reason") or meta.get("stop_reason")
    error = type(out["parsing_error"]).__name__ if out["parsing_error"] else "None"
    return (f"parsed={show(out['parsed'])} parsing_error={error} stop={stop} "
            f"calls={[c['name'] for c in raw.tool_calls]} invalid={len(raw.invalid_tool_calls)}")


def lookup(city: str) -> str:
    """Look up a city."""
    return city


def agent(llm, strategy, schema, tools):
    """Ask create_agent. If it asks the model a second time, that time the reply is good."""
    from langchain.agents import create_agent
    now.update(asked=0, retry_works=True)
    try:
        state = create_agent(llm, tools=tools, response_format=strategy(schema)).invoke({"messages": "hi"})
        got = show(state["structured_response"]) if "structured_response" in state else "no structured_response key"
        return got + (" on try 2" if now["asked"] > 1 else "")
    finally:
        now["retry_works"] = False


def table(title, rows):
    print(f"\n## {title}")
    widths = [max(len(r[i]) for r in rows) for i in range(len(rows[0]))]
    for row in rows:
        print("  ".join(cell.ljust(w) for cell, w in zip(row, widths)).rstrip())


def main():
    server = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}"
    models = []
    for package in ("langchain", "langchain-core", "langchain-openai", "langchain-anthropic", "openai", "anthropic", "pydantic"):
        try:
            print(package, version(package))
        except PackageNotFoundError:
            print(package, "not installed")
    try:
        from langchain_openai import ChatOpenAI
        for api, flag in (("Chat Completions", False), ("Responses", True)):
            llm = ChatOpenAI(model="fake", api_key="dummy", base_url=url + "/v1", max_retries=0, use_responses_api=flag)
            models += [(f"OpenAI {api}", llm, m) for m in ("function_calling", "json_mode", "json_schema")]
    except ImportError:
        pass
    try:
        from langchain_anthropic import ChatAnthropic
        for name, note in (("claude-haiku-5-5", "tool call forced"), ("claude-opus-5-6", "tool call not forced")):
            llm = ChatAnthropic(model=name, api_key="dummy", base_url=url, max_retries=0)
            models.append((f"Anthropic, {note}", llm, "function_calling"))
        models.append(("Anthropic", llm, "json_schema"))
    except ImportError:
        pass

    wrap = None
    if "--wrapper" in sys.argv:
        path = Path(__file__).with_name("structured_or_raise.py")
        spec = importlib.util.spec_from_file_location("structured_or_raise", path)
        wrap = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(wrap)

    for title, llm, method in models:
        views = {"invoke()": lambda s: show(llm.with_structured_output(s, method=method).invoke("hi"))}
        if "--stream" in sys.argv:
            views["stream(), last value"] = lambda s: last_of(llm.with_structured_output(s, method=method).stream("hi"))
        if "--raw" in sys.argv:
            views["include_raw=True"] = lambda s: raw_view(
                llm.with_structured_output(s, method=method, include_raw=True).invoke("hi"))
        if wrap:
            views["structured_or_raise"] = lambda s: show(wrap.structured_or_raise(llm, s, "hi", method=method))
        if "--agent" in sys.argv and method != "json_mode":
            from langchain.agents.structured_output import ProviderStrategy, ToolStrategy
            strategy = ToolStrategy if method == "function_calling" else ProviderStrategy
            views[f"create_agent, {strategy.__name__}"] = lambda s: agent(llm, strategy, s, [])
            views[f"create_agent with a tool, {strategy.__name__}"] = lambda s: agent(llm, strategy, s, [lookup])
        for view, run in views.items():
            rows = [["reply", *SCHEMAS]]
            for case in CASES:
                if case == "wrong tool name" and method != "function_calling":
                    continue
                if case in ("broken JSON", "wrong closing bracket") and "forced" in title and "stream" not in view:
                    continue  # Claude's API sends tool input as an object, so this can't arrive
                now.update(case=case, method=method)
                rows.append([case, *(attempt(lambda: run(s)) for s in SCHEMAS.values())])
            table(f"{title}, {method}, {view}", rows)
    server.shutdown()


if __name__ == "__main__":
    main()
