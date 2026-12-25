"""with_structured_output() that says why it failed, instead of returning None.

    from structured_or_raise import structured_or_raise, check
    invoice = structured_or_raise(llm, Invoice, "Read this invoice: ...")

    # async, or your own chain: build it with include_raw=True and check the result
    invoice = check(await llm.with_structured_output(Invoice, include_raw=True).ainvoke(text))

Use a Pydantic class. With a dict or TypedDict schema LangChain doesn't check the fields,
and neither does this. Errors LangChain or the SDK raise by themselves pass straight through.
"""
import json

from pydantic import BaseModel, ValidationError

CUT = {"length", "max_tokens", "max_output_tokens", "model_context_window_exceeded"}


class NoStructuredOutput(ValueError):
    def __init__(self, reason, detail, raw):
        super().__init__(f"{reason}: {detail}")
        self.reason, self.raw = reason, raw


def check(out):
    """Take the dict that include_raw=True returns. Return the parsed value or raise."""
    raw, parsed, error = out["raw"], out["parsed"], out["parsing_error"]
    meta = raw.response_metadata
    stops = [meta.get("finish_reason"), meta.get("stop_reason"),
             (meta.get("incomplete_details") or {}).get("reason")]
    stops = {str(s).lower() for s in stops if s}
    calls, broken, text = [c["name"] for c in raw.tool_calls], raw.invalid_tool_calls, str(raw.text)

    def fail(reason, detail):
        raise NoStructuredOutput(reason, detail, raw) from error

    if stops & CUT:
        fail("cut_off", "the reply hit the token limit, so any value in it is suspect")
    if stops & {"refusal", "content_filter"} or "Refusal" in type(error).__name__:
        fail("refusal", str(error or text)[:200])
    if "schema_enforcement_failed" in stops:
        fail("schema_failed", str(error)[:300])
    if broken:
        fail("broken_json", f"{broken[0]['name']} arguments: {str(broken[0]['args'])[:200]}")
    if calls and parsed is None and not isinstance(error, ValidationError):
        fail("other_tool", f"the model called {calls}")
    if error:
        fail("bad_fields" if calls or is_json(raw, text) else "not_json", str(error)[:300])
    if parsed is None and text.lstrip().startswith(("{", "[")) and not is_json(raw, text):
        fail("broken_json", text[:200])
    if parsed is None:
        fail("no_answer", f"stopped with {sorted(stops)}, no tool call, the model said: {text[:200]!r}")
    if len(calls) > 1:
        fail("extra_answers", f"{len(calls)} tool calls, LangChain keeps only one")
    if not calls and not is_json(raw, text):
        fail("repaired_json", f"LangChain closed or cut this JSON to make it parse: {text[-200:]!r}")
    if not isinstance(parsed, (dict, BaseModel)):
        fail("bad_fields", f"expected an object, got {parsed!r}")
    return parsed


def is_json(raw, text):
    """Is the JSON LangChain read complete? One code fence is fine, and so is text around it."""
    if raw.response_metadata.get("stop_reason") and isinstance(raw.content, list):  # Claude: the last block counts
        blocks = [b["text"] for b in raw.content if isinstance(b, dict) and b.get("type") == "text" and b["text"].strip()]
        text = blocks[-1] if blocks else text
    start, end = text.find("```"), text.rfind("```")
    inside = text[start + 3:end].strip().removeprefix("json") if 0 <= start < end else ""
    if text[:max(start, 0)].lstrip(" \n\r\t`").startswith(("{", "[")):  # LangChain reads this part, not the fence
        inside = ""
    for candidate in (text, inside):
        try:
            json.loads(candidate, strict=False)
            return True
        except ValueError:
            pass
    return False


def structured_or_raise(llm, schema, messages, **options):
    return check(llm.with_structured_output(schema, include_raw=True, **options).invoke(messages))
