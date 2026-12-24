"""Don't run a tool from a stream that never finished. Standard library only.

    guard = StreamGuard()
    for event in stream:            # or: async for
        guard.feed(event)
        ...                         # show text as it arrives, as usual
    for call in guard.tool_calls():      # raises StreamCut if anything is off
        run(call["name"], call["args"])

Feed it the raw events from OpenAI Chat Completions (stream=True), OpenAI
Responses, Anthropic Messages or Gemini (generate_content_stream). It wants
three things before it hands you a call: the model said it was finished, it
didn't stop for a bad reason such as the token limit, and the arguments are
complete JSON (no arguments at all counts as {}). Check the arguments against
your schema after that.
"""
import json

GOOD = {"tool_calls", "function_call", "stop", "tool_use", "completed", "STOP"}


class StreamCut(Exception):
    pass


class StreamGuard:
    def __init__(self):
        self.reason, self.calls = None, {}

    def _call(self, key, name=None, call_id=None):
        call = self.calls.setdefault(key, {"id": None, "name": None, "raw": ""})
        call["name"], call["id"] = name or call["name"], call_id or call["id"]
        return call

    def feed(self, e):
        kind = getattr(e, "type", None)
        if hasattr(e, "choices"):                                      # OpenAI chat
            for choice in e.choices[:1]:
                self.reason = choice.finish_reason or self.reason
                for t in (choice.delta and choice.delta.tool_calls) or []:
                    f = t.function
                    self._call(t.index, f and f.name, t.id)["raw"] += (f and f.arguments) or ""
        elif hasattr(e, "candidates"):                                 # Gemini, calls arrive whole
            for cand in (e.candidates or [])[:1]:
                if cand.finish_reason:
                    self.reason = getattr(cand.finish_reason, "value", cand.finish_reason)
                for part in (cand.content and cand.content.parts) or []:
                    if part.function_call:
                        f = part.function_call
                        if getattr(f, "partial_args", None) or getattr(f, "will_continue", None):
                            raise NotImplementedError("Gemini streamed arguments aren't handled here")
                        self._call(len(self.calls), f.name, f.id)["raw"] = json.dumps(f.args or {})
        elif kind == "content_block_start" and e.content_block.type == "tool_use":     # Anthropic
            self._call(e.index, e.content_block.name, e.content_block.id)
        elif kind == "content_block_delta" and e.delta.type == "input_json_delta":
            self._call(e.index)["raw"] += e.delta.partial_json
        elif kind == "message_delta":
            self.reason = e.delta.stop_reason or self.reason
        elif kind == "response.output_item.added" and e.item.type == "function_call":  # OpenAI Responses
            self._call(e.output_index, e.item.name, e.item.call_id)
        elif kind == "response.function_call_arguments.delta":
            self._call(e.output_index)["raw"] += e.delta
        elif kind in ("response.completed", "response.incomplete", "response.failed"):
            self.reason = kind.split(".")[1]

    def tool_calls(self):
        if self.reason is None:
            raise StreamCut("the stream ended before the model said it was done")
        if self.calls and self.reason not in GOOD:
            raise StreamCut(f"the model stopped early: {self.reason}")
        out = []
        for call in self.calls.values():
            try:
                args = json.loads(call["raw"] or "{}")
            except ValueError:
                raise StreamCut(f"half-finished arguments for {call['name']}: {call['raw']!r}") from None
            out.append({"id": call["id"], "name": call["name"], "args": args})
        return out
