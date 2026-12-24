"""A fake LLM server that cuts its own stream. Standard library only.

    python cut-stream-server.py            # listens on http://127.0.0.1:8399
    python cut-stream-server.py 9000 -v    # another port, and print every request body

Speaks four streaming formats: OpenAI Chat Completions, OpenAI Responses,
Anthropic Messages and Gemini. Every answer is one tool call:

    refund(order_id="A1", amount=1250)

The model name you send picks how the stream ends:

    full        everything arrives
    clean       cut after `"amount": 12`, then the HTTP body is ended properly
    close       same cut, no length and no chunks, the server just hangs up
    drop        same cut, chunked body, hangs up without the closing chunk
    lie         same half arguments, but with a normal ending stuck on
    clean-417   cut after byte 417 instead (works for close and drop too)

If the request already holds a tool result, it answers "done" in full.
It never calls anything and it needs no key. Don't expose it, it's a test toy.
"""
import json, re, sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ARGS = ['{"order_id": "A1", ', '"amount": 12', '50}']      # the cut lands after the second piece
WHOLE = json.loads("".join(ARGS))


def chat(done, args):
    base = {"id": "c1", "object": "chat.completion.chunk", "created": 1, "model": "fake"}
    def chunk(delta, finish=None):
        return None, {**base, "choices": [{"index": 0, "delta": delta, "finish_reason": finish}]}
    if done:
        return [chunk({"role": "assistant", "content": "done"}), chunk({}, "stop"), (None, "[DONE]")], 0
    call = lambda **f: {"tool_calls": [{"index": 0, **f}]}
    first = {"role": "assistant", "content": None,
             **call(id="call_1", type="function", function={"name": "refund", "arguments": ""})}
    parts = [chunk(call(function={"arguments": a})) for a in args]
    return [chunk(first), *parts, chunk({}, "tool_calls"), (None, "[DONE]")], 3


def responses(done, args):
    resp = {"id": "r2" if done else "r1", "object": "response", "created_at": 1, "model": "fake", "output": [], "tools": [],
            "parallel_tool_calls": True, "tool_choice": "auto", "status": "in_progress"}
    if done:
        text = {"type": "output_text", "text": "done", "annotations": []}
        item = {"id": "m1", "type": "message", "role": "assistant", "status": "completed", "content": [text]}
        at = {"item_id": "m1", "output_index": 0, "content_index": 0}
        middle = [{"type": "response.content_part.added", **at, "part": {**text, "text": ""}},
                  {"type": "response.output_text.delta", **at, "delta": "done", "logprobs": []},
                  {"type": "response.output_text.done", **at, "text": "done", "logprobs": []},
                  {"type": "response.content_part.done", **at, "part": text}]
    else:
        item = {"id": "f1", "type": "function_call", "call_id": "call_1", "name": "refund",
                "arguments": "".join(args), "status": "completed"}
        middle = [{"type": "response.function_call_arguments.delta", "item_id": "f1", "output_index": 0, "delta": a}
                  for a in args]
        middle.append({"type": "response.function_call_arguments.done", "item_id": "f1", "output_index": 0,
                       "name": "refund", "arguments": "".join(args)})
    empty = {**item, "status": "in_progress", **({"content": []} if done else {"arguments": ""})}
    usage = {"input_tokens": 1, "output_tokens": 1, "total_tokens": 2,
             "input_tokens_details": {"cached_tokens": 0}, "output_tokens_details": {"reasoning_tokens": 0}}
    events = [{"type": "response.created", "response": resp},
              {"type": "response.output_item.added", "output_index": 0, "item": empty}, *middle,
              {"type": "response.output_item.done", "output_index": 0, "item": item},
              {"type": "response.completed",
               "response": {**resp, "status": "completed", "output": [item], "usage": usage}}]
    return [(e["type"], {**e, "sequence_number": n}) for n, e in enumerate(events)], 4


def anthropic(done, args):
    if done:
        block, stop = {"type": "text", "text": ""}, "end_turn"
        deltas = [{"type": "text_delta", "text": "done"}]
    else:
        block, stop = {"type": "tool_use", "id": "toolu_1", "name": "refund", "input": {}}, "tool_use"
        deltas = [{"type": "input_json_delta", "partial_json": a} for a in args]
    events = [{"type": "message_start", "message": {
                  "id": "msg_1", "type": "message", "role": "assistant", "model": "fake", "content": [],
                  "stop_reason": None, "stop_sequence": None, "usage": {"input_tokens": 1, "output_tokens": 1}}},
              {"type": "content_block_start", "index": 0, "content_block": block},
              *({"type": "content_block_delta", "index": 0, "delta": d} for d in deltas),
              {"type": "content_block_stop", "index": 0},
              {"type": "message_delta", "delta": {"stop_reason": stop, "stop_sequence": None},
               "usage": {"output_tokens": 9}},
              {"type": "message_stop"}]
    return [(e["type"], e) for e in events], 4


def gemini(done, args):
    def chunk(part, finish=None):
        c = {"index": 0, "content": {"role": "model", "parts": [part]}}
        return None, {"candidates": [{**c, "finishReason": finish} if finish else c], "modelVersion": "fake"}
    if done:
        return [chunk({"text": "done"}, "STOP")], 0
    # Gemini sends a function call in one piece, so the cut lands in the text before it
    return [chunk({"text": "Refunding 12"}), chunk({"text": "50 now."}),
            chunk({"functionCall": {"name": "refund", "args": WHOLE}}, "STOP")], 1


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def do_POST(self):
        raw = self.rfile.read(int(self.headers["content-length"]))
        body = json.loads(raw)
        flat = json.dumps(body)
        done = any(m in flat for m in ('"role": "tool"', '"function_call_output"', '"tool_result"', '"functionResponse"'))
        fmt = (chat if "chat/completions" in self.path else responses if "responses" in self.path
               else anthropic if "messages" in self.path else gemini)
        model = body.get("model") or self.path.split("models/")[1].split(":")[0]
        how, at = re.search(r"(full|clean|close|drop|lie)(?:-(\d+))?$", model).groups()
        events, keep = fmt(done, ARGS[:2] if "lie" in model else ARGS)
        if done:
            how, at = "full", None
        sse = [((f"event: {name}\n" if name else "") + f"data: {d if isinstance(d, str) else json.dumps(d)}\n\n").encode()
               for name, d in events]
        out = b"".join(sse)
        if how not in ("full", "lie"):
            out = out[:int(at)] if at else b"".join(sse[:keep])

        if "-v" in sys.argv:
            print(flat, flush=True)
        self.send_response(200)
        self.send_header("content-type", "text/event-stream")
        self.send_header(*(("connection", "close") if how == "close" else ("transfer-encoding", "chunked")))
        self.end_headers()
        if how == "close":
            self.wfile.write(out)
        else:
            if out:
                self.wfile.write(b"%x\r\n%s\r\n" % (len(out), out))
            if how != "drop":
                self.wfile.write(b"0\r\n\r\n")             # the closing chunk: "that was everything"
        self.close_connection = how in ("close", "drop")

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    port = next((int(a) for a in sys.argv[1:] if a.isdigit()), 8399)
    print(f"http://127.0.0.1:{port}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
