---
name: Where your Pydantic limits end up
kind: Experiment
short: gt, le, pattern, max_length and friends through eight Python libraries. Some send them, some turn them into text, one refuses and one drops them.
metaTitle: Do Pydantic gt, le and pattern Reach the LLM? By SDK
metaDesc: Which Python SDKs send Pydantic limits like gt, le, pattern and max_length to the LLM, which turn them into text or reject them. With a test script.
h1: Do Pydantic limits like gt, le and pattern reach the model?
published: 2026-12-26
updated: 2026-12-26
order: 42
group: Engineering
services: llm-application-development, ai-automation
related: pydantic-dict-field-empty-structured-output, json-repair-truncated-output-wrong-values, extraction-accuracy-fresh-samples, ai-agent-tool-call-long-id-last-digits-wrong, pydantic-serializer-warnings-unexpected-value-data-lost, tool-docstring-args-description-sent-to-model-by-framework
---

It depends on the library. OpenAI's Python helper sends every limit I tried. Anthropic's helper moves number, length and `pattern` limits into the field's description, where they're only a hint. google-genai's `response_schema` accepts `ge` and `le` but raises an error for `gt`, `lt` and `multiple_of`. pydantic-ai drops `gt` and `lt` for Gemini without telling you. So keep the limits in your model, and check every answer against them yourself.

I pointed each library at a fake provider on my laptop, with a dummy key, and compared the request with Pydantic's own JSON schema. **I didn't test whether any provider enforces a limit.** No real API was called. What providers say about that is further down, quoted from their docs.

## What each library does with each limit

The test model is a made-up order:

```python the model behind the table
class Order(BaseModel):
    price: float = Field(gt=0, lt=1000)
    quantity: int = Field(ge=1, le=12)
    pack_size: int = Field(multiple_of=5)
    sku: str = Field(pattern=r"^[A-Z]{3}-\d{4}$")
    note: str = Field(min_length=3, max_length=40)
    tags: list[str] = Field(min_length=2, max_length=4)
    status: Literal["paid", "open"]
    kind: Literal["order"]
    due: date
```

- **Sent:** the keyword is in the request, on the right field.
- **Text:** the keyword is gone, and its value was added to the field's description.
- **Dropped:** gone, with nothing in its place.
- **Error:** the library raised before sending anything.

^ Python libraries, run on 25 December 2026. A string Literal and a plain date field are in the last two columns
| Call | gt, lt | ge, le | multiple_of | pattern | String length | List length | Literal | date |
|---|---|---|---|---|---|---|---|---|
| anthropic `messages.parse` | Text | Text | Text | **Text** | Text | Text | Sent | Sent |
| google-genai `interactions.create` with a JSON schema | Sent | Sent | Sent | Sent | Sent | Sent | Sent | Sent |
| google-genai `response_json_schema` | Sent | Sent | Sent | Sent | Sent | Sent | Sent | Sent |
| google-genai `response_schema` | **Error** | Sent | **Error** | Sent | Sent | Sent | Sent | Sent |
| instructor + Anthropic, `JSON_SCHEMA` | Text | Text | Text | Text | Text | Text | Sent | Sent |
| instructor + Anthropic, `TOOLS` | Sent | Sent | Sent | Sent | Sent | Sent | Sent | Sent |
| instructor + OpenAI, `JSON_SCHEMA` and `TOOLS` | Sent | Sent | Sent | Sent | Sent | Sent | Sent | Sent |
| langchain-anthropic, default | Sent | Sent | Sent | Sent | Sent | Sent | Sent | Sent |
| langchain-anthropic, `json_schema` | Text | Text | Text | Text | Text | Text | Sent | Sent |
| langchain-openai, default and `function_calling` | Sent | Sent | Sent | Sent | Sent | Sent | Sent | Sent |
| litellm to Anthropic | Text | Text | Text | **Sent** | Text | Text | Sent | Sent |
| litellm to Gemini or OpenAI | Sent | Sent | Sent | Sent | Sent | Sent | Sent | Sent |
| openai `chat.completions.parse` and `responses.parse` | Sent | Sent | Sent | Sent | Sent | Sent | Sent | Sent |
| pydantic-ai + Anthropic, default | Sent | Sent | Sent | Sent | Sent | Sent | Sent | Sent |
| pydantic-ai + Anthropic, `NativeOutput` | Text | Text | Text | Text | Text | Text | Sent | Sent |
| pydantic-ai + Google, default and `NativeOutput` | **Dropped** | Sent | Sent | Sent | Sent | Sent | Sent | Text |
| pydantic-ai + OpenAI, default and `NativeOutput` | Sent | Sent | Sent | Sent | Sent | Sent | Sent | Sent |

Versions: anthropic 2.25.0, google-genai 3.12.0, instructor 1.18.0, langchain-anthropic 1.9.3, langchain-openai 1.8.11, litellm 1.115.0, openai 3.76.1, pydantic 2.14.4, pydantic-ai 2.84.0.

`response_schema` behaved the same on the Gemini API and on Vertex. The old `min_items` and `max_items` arguments end up as the same two list keywords as `min_length` and `max_length`, so they get the same treatment.

"Sent" inside a tool isn't much of a promise either. The default modes of langchain-anthropic and pydantic-ai with Claude, and the three `TOOLS` and `function_calling` modes, go through a tool without `strict: true`. OpenAI calls that ["best effort"](https://developers.openai.com/api/docs/guides/function-calling). Anthropic says that without strict mode Claude ["might return incompatible types"](https://platform.claude.com/docs/en/agents-and-tools/tool-use/strict-tool-use).

## The parts that will bite you

### google-genai: ge=1 works, gt=0 doesn't

```text google-genai 3.12.0, response_schema with gt=0
1 validation error for Schema
properties.x.exclusiveMinimum
  Extra inputs are not permitted
```

The SDK turns your model into its own [`Schema` class](https://github.com/googleapis/python-genai/blob/v3.12.0/google/genai/types.py). That class has `minimum` and `maximum`, and nothing for `exclusiveMinimum`, `exclusiveMaximum` or `multipleOf`. One such field and the whole request stays home.

Three more things that fail the same way:

- `PositiveInt`, because it's `gt=0` under a nicer name.
- `set[str]`, because of `uniqueItems`.
- A `Literal` with numbers, like `Literal[1, 2, 3]`. That class wants enum values as strings.

For whole numbers, write `ge=1` instead of `gt=0`. It means the same thing. For floats there's no clean equal, so use `response_json_schema=Order.model_json_schema()`, which sent all of it.

### Anthropic: your regex becomes a comment

This is what `messages.parse` sends for `sku`:

```json anthropic 2.25.0
{"type": "string", "title": "Sku", "description": "{pattern: ^[A-Z]{3}-\\d{4}$}"}
```

For number limits that makes sense, because the API doesn't take them. But Anthropic's docs [list `pattern` as supported](https://platform.claude.com/docs/en/build-with-claude/structured-outputs/schema-rules), minus lookaheads, backreferences and word boundaries. [The helper](https://github.com/anthropics/anthropic-sdk-python/blob/v2.25.0/src/anthropic/lib/_parse/_transform.py) has no case for it, so it lands in the leftovers that get written into the description. LiteLLM sends it as a real keyword.

You can put it back yourself. `claude_sender` in the script at the end does that, and I checked that the keyword goes out. Whether the real API accepts your regex is something to try with your key.

One list limit does survive the helper: `min_length=1` on a list, since the API supports `minItems` of 0 and 1.

### pydantic-ai with Gemini: gt and lt vanish

No error and no text in the description. [The source](https://github.com/pydantic/pydantic-ai/blob/v2.84.0/pydantic_ai_slim/pydantic_ai/profiles/google.py) removes both, with a comment saying they're "NOT yet supported". Use `ge` and `le` there too. It still checks the answer against your real model.

With OpenAI it has another surprise: one `set[str]` field turns strict mode off for the whole request. A `list[str]` keeps it on.

### Some limits never leave Pydantic

`Field(ge=date(2026, 1, 1))` on a date isn't in Pydantic's own JSON schema, so no library can send it. Same for `decimal_places`, and for anything inside a validator function. If the model should know about it, write it in the description.

A plain `dict` field has its own, worse problem. That's [a separate note](/notes/pydantic-dict-field-empty-structured-output).

## What the providers say they enforce

This table is documentation, not something I measured. I read all three pages on 25 December 2026. I found no "last updated" date on any of them.

^ What each provider documents for JSON output with a schema
| Limit | [Anthropic](https://platform.claude.com/docs/en/build-with-claude/structured-outputs/schema-rules) | [Gemini API](https://aistudio.google.com/docs/structured-output) | [OpenAI](https://developers.openai.com/api/docs/guides/structured-outputs) |
|---|---|---|---|
| gt, lt | Number limits "return a 400 error" | Not on the list | Supported |
| ge, le | Number limits "return a 400 error" | Supported, "inclusive value" | Supported |
| multiple_of | "return a 400 error" | Not on the list | Supported |
| pattern | Supported, simple regex only | Not on the list | Supported |
| String length | Accepted, but the API "doesn't enforce them" | "ignored by the server" | Supported |
| List length | Only a minimum of 0 or 1, the rest is a 400 | "`minItems` and `maxItems` are enforced" | Supported |
| Literal | Supported | `enum` is supported. With `response_json_schema` a one-value Literal goes out as `const`, which isn't on the list | Supported |
| date | Supported | Supported | Supported |

The small print:

- **OpenAI:** fine-tuned models lose the string, number and list limits. And if you read somewhere that `minItems` doesn't work, check the date. The [forum thread](https://community.openai.com/t/min-maxitems-are-not-supported-in-structured-output/958567) that says so started in September 2024, and the person who said no in it wrote "They are now, yes" in February 2026.
- **Anthropic:** on Claude 5.5 and older, a `Literal` value [can come back with different capitalization](https://platform.claude.com/docs/en/build-with-claude/structured-outputs/earlier-models). Pydantic then rejects it, so compare without case if you use those models.
- **Vertex:** its [list of supported fields](https://docs.cloud.google.com/vertex-ai/generative-ai/docs/multimodal/control-generated-output) (updated 25 December 2026) has `minimum`, `maximum`, `minItems`, `maxItems`, `enum` and `format`. It has no `pattern` and no string length, and says an unsupported field is ignored.
- **Raw schemas:** by those docs, putting `Order.model_json_schema()` straight into Anthropic's `output_config` gets you a 400. The helper exists for a reason.

So `max_length=40` with google-genai is "Sent" in my table, and ignored according to Google.

## What happens when the answer breaks a limit

I had the fake provider answer with `"quantity": 99`, where the limit is 12. Everything else in the answer was fine. Default settings, except that network retries were off.

^ Same bad answer, every library. For response_schema I used a version of the model it accepts
| Call | Requests made | What you get |
|---|---|---|
| anthropic `messages.parse` | 1 | `ValidationError` |
| google-genai `interactions.create` | 1 | The text, with 99 in it |
| google-genai `response_json_schema` | 1 | `parsed` is a plain dict, with 99 in it |
| google-genai `response_schema` | 1 | **`parsed` is `None`, no error** |
| instructor, all four modes above | 4 | `InstructorRetryException` |
| langchain-anthropic, langchain-openai | 1 | `ValidationError`, or `OutputParserException` with Anthropic's `json_schema` |
| litellm | 1 | The text, with 99 in it |
| openai, both `parse` calls | 1 | `ValidationError` |
| pydantic-ai, all six modes above | 2 | `OutputRetriesExceeded` |

The `response_schema` row is the nasty one. The SDK [catches the validation error and moves on](https://github.com/googleapis/python-genai/blob/v3.12.0/google/genai/types.py), so if you don't check for `None` you find out somewhere else. LiteLLM has an `enable_json_schema_validation` switch that's off by default. I didn't test it.

instructor and pydantic-ai already retry for you. Don't wrap another retry around them, or with instructor one bad answer turns into eight requests.

## The pattern: keep the limits, check locally, retry once

1. Keep every limit in the Pydantic model, including the ones your provider ignores.
2. Send as much of the schema as the provider takes.
3. Validate the text yourself with `model_validate_json`.
4. If it fails, send the answer and the exact errors back, once.
5. If it fails again, raise. Log it, send it to a person, do anything except use it.

```python the core of one-retry-with-error.py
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
```

```text what the model gets on the second try
That JSON breaks these rules:
- quantity: Input should be less than or equal to 12. You sent '99'
- sku: String should match pattern '^[A-Z]{3}-\d{4}$'. You sent 'abc'
Send the whole corrected JSON.
```

`send` takes messages and returns text. [one-retry-with-error.py](/notes/one-retry-with-error.py) has one for Anthropic, Gemini and OpenAI. I ran all three against the fake provider with a bad answer first and a good one second: two requests each, valid result. How often a real model fixes its mistake is something I can't tell you from that.

Two warnings. A refusal or an answer that got cut off isn't a validation problem, so the senders raise on those instead of retrying. And a retry can push the model into inventing a value just to pass. If "I don't know" is a real answer, let the field be `None`.

## Check your own model

[pydantic-limits-by-sdk.py](/notes/pydantic-limits-by-sdk.py) does the first table for your model and the libraries you have installed. It only talks to your own machine and blocks any other address.

```bash
python pydantic-limits-by-sdk.py mymodels.py:Booking
```

Here's part of the output for a small model with a `PositiveInt`, a number `Literal` and a date limit:

```text
not in Pydantic's own JSON schema, so no library can send it: day ge=2026-01-01

anthropic messages.parse  [output_config.format]
  sent       stars Literal[3, 4, 5], day format=date
  moved      guests gt=0, nights le=30, nights ge=1, code pattern=^[A-Z]{2}\d{3}$

google-genai response_schema  [nothing sent, ValidationError]
  sent alone nights le=30, nights ge=1, code pattern=^[A-Z]{2}\d{3}$, day format=date
  rejected   guests gt=0, stars Literal[3, 4, 5]
  error      4 validation errors for Schema properties.guests.exclusiveMinimum Extra inputs are not permitted properties.stars.enum.0 Input should be a v

pydantic-ai + google default  [tool]
  sent       nights le=30, nights ge=1, code pattern=^[A-Z]{2}\d{3}$, stars Literal[3, 4, 5]
  moved      day format=date
  dropped    guests gt=0
```

"Sent alone" means the field is fine by itself, but the full model won't go out until you change the rejected ones. Add `--only anthropic` to pick libraries, `--schema` to see the whole request schema, or `--reply '{...}'` to see what each library does with a bad answer. Run it again after an upgrade, because this can change between versions.

## What I didn't test

- **Enforcement.** No real model answered anything here. Send yours a prompt that invites a bad value, a few dozen times, and count.
- **instructor with Gemini and LangChain with Gemini.** I didn't have the packages they need.
- **Streaming, async clients, TypeScript.**
- **Other models and settings.** Some libraries choose the mode from the model name or the schema: with a dict field in the model, LiteLLM sent Claude a tool instead. I used `claude-opus-4-8`, `gemini-3.5-flash` and `gpt-5.2`. The names are at the top of the routes section in the script, so put yours in.

## Quick answers

### Does Field(gt=0) work with Gemini structured output?

Not with google-genai's `response_schema`: version 3.12.0 raises a `ValidationError` before sending. For integers use `ge=1`. For floats pass `response_json_schema=Model.model_json_schema()` and validate the answer yourself. Google's docs list only the inclusive `minimum` and `maximum`, so don't count on `gt` being enforced.

### Does OpenAI structured output support minItems, minimum and pattern?

Its docs list all three as supported, along with `maxItems`, `maximum`, the exclusive versions, `multipleOf` and string lengths. Fine-tuned models are the exception. Older posts that say otherwise were written before that.

### Should I remove limits the provider doesn't enforce?

No. They're what catches the bad answer on your side. Only change the ones that stop the request, like `gt` with `response_schema`, and pick a form that means the same thing.

## Sources

- [Anthropic: structured outputs schema rules](https://platform.claude.com/docs/en/build-with-claude/structured-outputs/schema-rules)
- [Anthropic: structured outputs SDK helpers](https://platform.claude.com/docs/en/build-with-claude/structured-outputs/sdk-helpers)
- [Anthropic: structured outputs on Claude 5.5 and earlier](https://platform.claude.com/docs/en/build-with-claude/structured-outputs/earlier-models)
- [Anthropic: strict tool use](https://platform.claude.com/docs/en/agents-and-tools/tool-use/strict-tool-use)
- [Google: Gemini API structured outputs](https://aistudio.google.com/docs/structured-output)
- [Google Cloud: structured output, supported schema fields](https://docs.cloud.google.com/vertex-ai/generative-ai/docs/multimodal/control-generated-output)
- [OpenAI: structured outputs](https://developers.openai.com/api/docs/guides/structured-outputs)
- [OpenAI: function calling, strict mode](https://developers.openai.com/api/docs/guides/function-calling)
- [OpenAI community: minItems and maxItems in structured output](https://community.openai.com/t/min-maxitems-are-not-supported-in-structured-output/958567)
- [anthropic-sdk-python 2.25.0: schema transform](https://github.com/anthropics/anthropic-sdk-python/blob/v2.25.0/src/anthropic/lib/_parse/_transform.py)
- [python-genai 3.12.0: Schema class and response parsing](https://github.com/googleapis/python-genai/blob/v3.12.0/google/genai/types.py)
- [pydantic-ai 2.84.0: Google schema transformer](https://github.com/pydantic/pydantic-ai/blob/v2.84.0/pydantic_ai_slim/pydantic_ai/profiles/google.py)
