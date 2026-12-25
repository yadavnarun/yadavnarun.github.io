"""Check the answer against your real Pydantic model. If it breaks a limit, retry once with the error.

  python one-retry-with-error.py        # runs the checks below with a fake model, needs only pydantic

Copy ask_with_one_retry() and the sender for your provider. A sender takes a list of messages and
returns the answer as text. shape is your Pydantic class. A sender should raise on a refusal or a cut-off answer: a retry with a
validation error doesn't fix those.
"""
from pydantic import BaseModel, Field, ValidationError


def ask_with_one_retry(send, shape, messages):
    text = send(messages)
    try:
        return shape.model_validate_json(text)
    except ValidationError as e:
        problems = "\n".join(
            f"- {'.'.join(map(str, p['loc'])) or 'answer'}: {p['msg']}. You sent {str(p['input'])[:80]!r}"
            for p in e.errors(include_url=False)[:20])
    text = send([*messages, {"role": "assistant", "content": text}, {
        "role": "user", "content": f"That JSON breaks these rules:\n{problems}\nSend the whole corrected JSON."}])
    return shape.model_validate_json(text)      # a second bad answer raises: log it, don't use it


def claude_sender(client, shape, **options):
    """Anthropic. The helper turns regex patterns into description text, so put them back."""
    from anthropic import transform_schema

    def restore(sent, own):
        if isinstance(sent, dict) and isinstance(own, dict):
            if isinstance(own.get("pattern"), str):
                sent["pattern"] = own["pattern"]
            for key in own.keys() & sent.keys():
                restore(sent[key], own[key])
        elif isinstance(sent, list) and isinstance(own, list):
            for pair in zip(sent, own):
                restore(*pair)
        return sent

    schema = restore(transform_schema(shape), shape.model_json_schema())

    def send(messages):
        r = client.messages.create(messages=messages, output_config={"format": {"type": "json_schema", "schema": schema}}, **options)
        if r.stop_reason != "end_turn" or not r.content:
            raise RuntimeError(f"no complete answer: {r.stop_reason}")
        return "".join(b.text for b in r.content if b.type == "text")
    return send


def openai_sender(client, shape, **options):
    from openai.lib._pydantic import to_strict_json_schema      # what .parse() uses, private name
    fmt = {"type": "json_schema", "json_schema": {
        "name": shape.__name__, "strict": True, "schema": to_strict_json_schema(shape)}}

    def send(messages):
        choice = client.chat.completions.create(messages=messages, response_format=fmt, **options).choices[0]
        if choice.finish_reason != "stop" or not choice.message.content:
            raise RuntimeError(f"no complete answer: {choice.message.refusal or choice.finish_reason}")
        return choice.message.content
    return send


def gemini_sender(client, shape, **options):
    """google-genai. response_json_schema accepts gt, lt and multiple_of. response_schema doesn't."""
    config = {"response_mime_type": "application/json", "response_json_schema": shape.model_json_schema()}

    def send(messages):
        roles = {"assistant": "model", "user": "user"}
        contents = [{"role": roles[m["role"]], "parts": [{"text": m["content"]}]} for m in messages]
        r = client.models.generate_content(contents=contents, config=config, **options)
        if not r.candidates or r.candidates[0].finish_reason != "STOP" or not r.text:
            raise RuntimeError("no complete answer")
        return r.text
    return send


if __name__ == "__main__":
    class Order(BaseModel):
        quantity: int = Field(ge=1, le=12)
        sku: str = Field(pattern=r"^[A-Z]{3}-\d{4}$")

    good, bad = '{"quantity": 9, "sku": "ABC-1234"}', '{"quantity": 99, "sku": "abc"}'
    question = [{"role": "user", "content": "Read the order."}]

    def fake(*answers):
        calls, left = [], list(answers)
        def send(messages):
            calls.append(messages)
            return left.pop(0)
        return send, calls

    send, calls = fake(good)
    assert ask_with_one_retry(send, Order, question).quantity == 9 and len(calls) == 1
    send, calls = fake(bad, good)
    assert ask_with_one_retry(send, Order, question).quantity == 9 and len(calls) == 2
    print(calls[1][-1]["content"])
    send, calls = fake(bad, bad)
    try:
        ask_with_one_retry(send, Order, question)
        raise SystemExit("a second bad answer must raise")
    except ValidationError:
        assert len(calls) == 2
    send, calls = fake("not json", good)
    assert ask_with_one_retry(send, Order, question).quantity == 9
    assert question == [{"role": "user", "content": "Read the order."}]
    print("OK: good answer 1 call, bad then good 2 calls, bad twice raises after 2 calls")
