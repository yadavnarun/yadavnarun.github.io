---
name: The dict field that's always empty
kind: Debugging
short: One Pydantic model, six Python libraries, and the schema each one really sends. In some of them a dict field can only be {}.
metaTitle: Pydantic dict Field Always Empty in LLM Structured Output
metaDesc: A dict field in LLM structured output can be sent as an object that only allows {}. The real schema from six Python libraries, and a tested fix.
h1: Why your Pydantic dict field always comes back empty
published: 2026-12-25
updated: 2026-12-25
order: 30
group: Engineering
services: llm-application-development
related: extraction-accuracy-fresh-samples, llm-stream-cut-off-no-error, agent-tests-that-pass-without-testing, pydantic-field-constraints-structured-output-by-sdk, pydantic-serializer-warnings-unexpected-value-data-lost, ai-agent-overwrites-fields-with-null-strict-mode-optional-arguments
---

A `dict` field has no fixed keys, and strict structured output only allows keys your schema lists. Anthropic's Python helper sends it as an object with no properties and `additionalProperties: false`, so `{}` is the only legal answer. OpenAI's helper sends the open dict, which its docs say is rejected. Gemini depends on the parameter you use. The fix: ask for key/value pairs and turn them back into a dict.

It's a nasty bug because `{}` is a perfectly valid `dict[str, int]`. Pydantic is happy, the status is 200, and most of these libraries don't warn you.

## What each library sends for a dict

I pointed each library at a fake provider on my laptop, with a dummy key, and printed the request. The field is `scores: dict[str, int]`. The last column is a plain JSON Schema check: is `{"scores": {"math": 3}}` allowed by what was sent?

^ One dict field, latest releases on 25 December 2026. "Default" means no mode or method chosen
| Call | What went out for the field | Filled dict allowed? |
|---|---|---|
| anthropic `messages.parse` | `"properties": {}, "additionalProperties": false` | **No, only `{}`** |
| google-genai `response_json_schema` | `"additionalProperties": {"type": "integer"}` | Yes |
| google-genai `response_schema`, Developer API | Nothing, `ValueError` | Not sent |
| google-genai `response_schema`, Vertex | `"additional_properties": {"type": "integer"}` | Yes, but read on |
| instructor + Anthropic, default | Open dict, in a tool | Yes |
| instructor + Anthropic, `JSON_SCHEMA` | Same as anthropic `messages.parse` | **No, only `{}`** |
| instructor + OpenAI, default | Open dict, in a tool, no `strict` | Yes |
| instructor + OpenAI, `JSON_SCHEMA` | Nothing, `ValueError` | Not sent |
| langchain-anthropic, default | Open dict, in a tool | Yes |
| langchain-anthropic, `json_schema` | Same as anthropic `messages.parse` | **No, only `{}`** |
| langchain-openai, default | Open dict with `strict: true` | Yes, but read on |
| openai `chat.completions.parse` and `responses.parse` | Open dict with `strict: true` | Yes, but read on |
| pydantic-ai + Anthropic, default | Open dict, in a tool | Yes |
| pydantic-ai + Anthropic, `NativeOutput` | Same as anthropic `messages.parse`, plus a warning | **No, only `{}`** |
| pydantic-ai + Google, default and `NativeOutput` | Open dict | Yes |
| pydantic-ai + OpenAI, default and `NativeOutput` | Open dict, strict mode off | Yes |

"Allowed" is about the schema only. I made no real API calls, so I can't tell you what any model answered. "The schema only allows `{}`" is something I can prove. "The model returned `{}`" is something you have to see in your own logs.

`dict[str, Any]`, a bare `dict`, `dict[str, SomeModel]` and `list[dict[str, int]]` behaved the same way as `dict[str, int]` in every row.

Versions: anthropic 2.25.0, google-genai 3.12.0, instructor 1.18.0, langchain-anthropic 1.9.3, langchain-openai 1.8.11, openai 3.76.1, pydantic 2.14.4, pydantic-ai 2.84.0. I didn't have LangChain's Google package.

## Why, provider by provider

### Anthropic: accepted, and empty

The helper [removes the dict's value type and sets `additionalProperties` to false](https://github.com/anthropics/anthropic-sdk-python/blob/v2.25.0/src/anthropic/lib/_parse/_transform.py). Anthropic [documents the result](https://platform.claude.com/docs/en/build-with-claude/structured-outputs/schema-rules): "The API accepts an object with empty or missing `properties`, but Claude can only return `{}` for it."

You get no error from the SDK, LangChain or instructor. Only pydantic-ai warned me, and only in `NativeOutput`. There's an [open issue](https://github.com/anthropics/anthropic-sdk-python/issues/1817) asking for something louder. It was filed for dicts with a key pattern, and a comment adds plain ones.

The three Anthropic defaults that go through a tool don't have this problem, because they don't set `strict`. Switch the same model to `json_schema` or `NativeOutput` and the dict closes.

### OpenAI: rejected, not empty

OpenAI's docs say `additionalProperties: false` ["must always be set in objects"](https://developers.openai.com/api/docs/guides/structured-outputs), and that `strict: true` with an unsupported schema gets you an error. The Python helper only adds `false` [when the key is missing](https://github.com/openai/openai-python/blob/v3.76.1/src/openai/lib/_pydantic.py). A Pydantic dict already has the key, so it goes out open. By the docs that's a 400. I read that, I didn't trigger it.

If you do get a silent `{}` here, check your Pydantic version. A user in [issue 2004](https://github.com/openai/openai-python/issues/2004) reports that before 2.11 a `dict[str, Any]` had no `additionalProperties` at all. I gave the current helper that old shape, and it closed it to `{}`. The reply that closed the issue: arbitrary-key dicts "cannot be represented this way", use explicit fields or "typed key/value entries".

pydantic-ai goes another way. One dict field and it stops sending `strict: true` for the **whole** request. Your other fields lose the guarantee too. A plain default like `priority: str = "normal"` does the same.

### Gemini: depends on the parameter

- **`response_json_schema`** sends the dict untouched, and the [Gemini API docs](https://ai.google.dev/gemini-api/docs/structured-output) list `additionalProperties` as supported, "a boolean or a schema".
- **`response_schema` on the Developer API** raises a `ValueError` before anything is sent. A contributor to the SDK [recommends `response_json_schema`](https://github.com/googleapis/python-genai/issues/1815#issuecomment-3627457125) instead.
- **`response_schema` on Vertex** sends it, but the [supported fields list](https://docs.cloud.google.com/vertex-ai/generative-ai/docs/multimodal/control-generated-output) (updated 23 December 2026) doesn't include `additionalProperties`, and says an unsupported field is ignored. An object with no named keys is all that's left. That's my reading, and it fits an [open issue](https://github.com/googleapis/python-genai/issues/2889) where a user got `{}` every time and didn't notice for weeks.

There's also a hole in the `ValueError`. Write `Optional[dict[str, int]] = None` and [the check](https://github.com/googleapis/python-genai/blob/v3.12.0/google/genai/_transformers.py) misses it, because it runs before the `Optional` is unwrapped. The request then goes out with `additional_properties` in it.

instructor's Gemini modes need a package I didn't have (`jsonref`). With a small stand-in for it, its default tool mode sent just `{"type": "OBJECT"}`: no value type, and none of the limits either. [The source](https://github.com/567-labs/instructor/blob/v1.18.0/instructor/v2/providers/gemini/utils.py) agrees.

## The fix: ask for pairs, keep your dict

If you know the keys, use a nested model with real fields. That includes `dict[Literal["a", "b"], int]`, which the Anthropic helper closes like any other dict.

If you don't, use a list of `key` and `value`. You don't have to change the rest of your code, because Pydantic can [show one type in the schema and store another](https://docs.pydantic.dev/latest/concepts/validators/) (version 2.9 or newer):

```python the core of pairs-to-dict.py
def pairs_to_dict(value: Any) -> Any:
    if isinstance(value, dict):          # your own code and tests can still pass a dict
        return value
    out = {}
    for pair in value if isinstance(value, list) else [value]:
        if not isinstance(pair, dict) or pair.keys() != {"key", "value"} or not isinstance(pair["key"], str):
            raise ValueError('expected a list of {"key": ..., "value": ...}')
        if pair["key"] in out:           # a dict would silently keep only the last one
            raise ValueError(f"key {pair['key']!r} appears twice")
        out[pair["key"]] = pair["value"]
    return out


class IntPair(BaseModel):
    key: str
    value: int


class Report(BaseModel):
    scores: Annotated[dict[str, int], BeforeValidator(pairs_to_dict, json_schema_input_type=list[IntPair])]
```

```text what the model sees, and what you get
schema: {"items": {"$ref": "#/$defs/IntPair"}, "title": "Scores", "type": "array"}
parsed: {'math': 3, 'art': 5}
```

I ran `Report` through every call in the table, with the fake provider answering in pairs. All of them sent a schema that allows the answer, and all of them gave me back `{'math': 3, 'art': 5}`. pydantic-ai turned OpenAI's strict mode back on by itself.

The duplicate check matters. A list can hold the same key twice and a dict can't, so without it you lose a value and never know.

Until you've changed the field, `Field(min_length=1)` on the dict makes an empty one fail validation. It doesn't fix anything, but the bug gets loud. Only do it where empty is always wrong.

## Limits, defaults and optionals

Same method, other fields. These are the three provider SDKs:

^ What happens to the rest of your model on the way out
| Field | anthropic `messages.parse` | google-genai `response_schema` | openai `parse` |
|---|---|---|---|
| `ge=1, le=5` | Moved into the description as text | Sent | Sent |
| `gt=0, lt=1` | Moved into the description | `ValidationError`, nothing sent | Sent |
| String `min_length`, `max_length` | Moved into the description | Sent | Sent |
| List of 2 to 4 items | Moved into the description | Sent | Sent |
| `priority: str = "normal"` | Default moved into the description, field stays optional | Default sent, field stays optional | Default sent, but the field becomes **required** |
| `note: Optional[str] = None` | `null` allowed, field stays optional | `nullable`, field stays optional | `null` allowed, field becomes required |

Three things to take from it:

- **Sent doesn't mean enforced.** Google says `minLength` and `maxLength` [are ignored by the server](https://ai.google.dev/gemini-api/docs/structured-output). OpenAI lists number, string and array limits [as supported](https://developers.openai.com/api/docs/guides/structured-outputs), with fewer on fine-tuned models.
- **Text is a hint.** On Anthropic, `ge=1, le=5` arrives as the words `{maximum: 5, minimum: 1}`. The SDK still checks the answer against your real model. When my fake provider answered 9, I got a `ValidationError`.
- **With OpenAI's strict mode, your default isn't used for a missing field.** The field is required, so the model has to write something. If "not found" is a real answer, allow `None` and say so in the description.

pydantic-ai with Gemini drops `gt` and `lt` from the schema without a word, so use `ge` and `le` there too.

## Check your own model

[flag-schema-fields.py](/notes/flag-schema-fields.py) needs only Pydantic. It reads your model and lists the risky fields, nested ones included:

```bash
python flag-schema-fields.py mymodels.py:Ticket
```

```text output for the built-in example
DICT    scores              open-ended keys: use a key/value list, or a model if you know the keys
DICT    history[]           open-ended keys: use a key/value list, or a model if you know the keys
limit   rating              minimum=1, maximum=5: may be text or ignored, validate the answer
limit   share               exclusiveMinimum=0, exclusiveMaximum=1: use ge/le for Gemini's response_schema
limit   code                minLength=3, maxLength=8: may be text or ignored, validate the answer
default priority            default='normal': some send it as text, OpenAI strict requires the field
```

It exits with 1 when it finds a dict or an object with no fields, so you can put it in CI.

[schema-on-the-wire.py](/notes/schema-on-the-wire.py) shows the real thing: it starts the fake provider and prints what your installed libraries send for your model. It skips what isn't installed and blocks connections to any other address. Rerun it after an upgrade, because this behaviour changes between versions.

```bash
python schema-on-the-wire.py mymodels.py:Ticket --only anthropic
```

[pairs-to-dict.py](/notes/pairs-to-dict.py) is the converter with its checks.

## What I didn't test

- Real models and real servers. Everything about how a provider reacts comes from its docs or from a linked issue.
- Streaming partial objects, async clients, and the TypeScript SDKs.
- Your settings. Turning on thinking or picking another model can make a framework choose another mode, so check the request you actually send.

## Quick answers

### Why does my dict field return {} with no error?

Because `{}` is valid for a dict, and in some libraries the schema that was sent allows nothing else. Print the outgoing schema. If the field says `"properties": {}` and `"additionalProperties": false`, the model had no legal way to fill it.

### Can OpenAI structured outputs return a dict with arbitrary keys?

Not in strict mode. OpenAI requires `additionalProperties: false` on every object. Keys that follow a pattern are a gray area: the docs only mention `patternProperties` as unsupported on fine-tuned models, and I didn't test it on a real model. Use named fields or a list of key/value pairs. JSON mode with your own validation also works, but without the schema guarantee.

### Does dict[str, str] work better than dict[str, Any]?

It made no difference to whether the dict was closed, rejected or sent open in any library I ran. The problem is the open keys, not the value type.

## Sources

- [Anthropic: structured outputs schema rules](https://platform.claude.com/docs/en/build-with-claude/structured-outputs/schema-rules)
- [Anthropic: how the SDK helpers transform schemas](https://platform.claude.com/docs/en/build-with-claude/structured-outputs/sdk-helpers)
- [OpenAI: structured outputs](https://developers.openai.com/api/docs/guides/structured-outputs)
- [Google: Gemini API structured outputs](https://ai.google.dev/gemini-api/docs/structured-output)
- [Google Cloud: structured output, supported schema fields](https://docs.cloud.google.com/vertex-ai/generative-ai/docs/multimodal/control-generated-output)
- [Pydantic: validators and json_schema_input_type](https://docs.pydantic.dev/latest/concepts/validators/)
- [anthropic-sdk-python issue 1817](https://github.com/anthropics/anthropic-sdk-python/issues/1817)
- [openai-python issue 2004](https://github.com/openai/openai-python/issues/2004)
- [python-genai issue 2889](https://github.com/googleapis/python-genai/issues/2889)
- [python-genai issue 1815](https://github.com/googleapis/python-genai/issues/1815)
