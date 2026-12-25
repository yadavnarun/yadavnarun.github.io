---
name: The Pydantic warning that isn't the data loss
kind: Debugging
short: What the Pydantic serializer warning means, whether your data is gone, and the dumps that lose data without any warning.
metaTitle: PydanticSerializationUnexpectedValue: Is Data Lost?
metaDesc: Pydantic serializer warnings mean a value didn't match its type. Usually the data is still in the dump. The silent cases lose it. Tested on 2.14.4.
h1: Pydantic serializer warnings: did you lose data?
published: 2026-12-26
updated: 2026-12-26
order: 57
group: Engineering
services: llm-application-development
related: pydantic-dict-field-empty-structured-output, agent-tests-that-pass-without-testing, llm-failover-lost-tool-calls, langgraph-deserializing-unregistered-type-blocked-becomes-dict
---

Probably not. `PydanticSerializationUnexpectedValue` means a value didn't match its field's type, so Pydantic dumped it by its real type. On pydantic 2.14.4, 10 of my 11 cases that warned kept the data. The exception had a wrong model nested inside a union member. The silent dumps are worse: 10 of the 12 cases with no warning lost data. So compare the object with its dump, and don't trust the warning either way.

I picked the cases, so those counts aren't rates. They only show that the warning and the loss are two separate things.

## Which dumps warn, and which lose data

I built small models without validation, the way SDKs do it, put a marker in the part at risk, and looked for it in the dump. `A` and `B` are ordinary models with one field each.

^ Pydantic 2.14.4, made-up data. model_dump and model_dump_json agreed on every row
| What's in the field | Field type | Warns | Data in the dump |
|---|---|---|---|
| Wrong model | `A` or `A \| None` | No | **Lost**, you get `{}` |
| Wrong model | `list[A]`, `dict[str, A]` | No | **Lost**, each item is `{}` |
| Wrong model | `A \| B`, `list[A \| B]` | Yes | Kept |
| Right model with a wrong model inside it | `Holder \| B` | Yes | **Lost**, inner part is `{}` |
| Unknown tag | Tagged union | Yes | Kept |
| Subclass of `A` with an extra field | `A` or `A \| B` | No | **Extra field lost** |
| Dataclass subclass with an extra field | The base dataclass | No | **Extra field lost** |
| Plain Python object with an extra attribute | `A` | No | **Extra attribute lost** |
| Raw dict with a new key | `A` | Yes | Kept |
| Raw dict with a new key | One TypedDict | No | **New key lost** |
| Raw dict with a new key | Union of two TypedDicts | Yes | Kept |
| Model with a deleted field | The model itself | No | The rest is kept |
| Model with a deleted field | Union | Yes | The rest is kept |
| String in `int`, list in `str`, tuple in `list` | Plain type | Yes | Kept, wrong type and all |
| Value outside a `Literal` | `Literal["x"]` | No | Kept |
| Item appended to a default list | `list[str]`, dumped with `exclude_unset=True` | No | **Whole list lost** |

[pydantic_warning_cases.py](/notes/pydantic_warning_cases.py) prints all 23 rows for your version. Add `--text` for the warnings.

## Why the bad case is the quiet one

```python same wrong object, two field types
class Usage(BaseModel):
    tokens: int = 0

class Error(BaseModel):
    text: str

class Note(BaseModel):
    text: str

class Reply(BaseModel):
    usage: Usage

class Reply2(BaseModel):
    usage: Usage | Error

bad = Note(text="hello")
Reply.model_construct(usage=bad).model_dump()    # {'usage': {}}                 silent
Reply2.model_construct(usage=bad).model_dump()   # {'usage': {'text': 'hello'}}  warning
```

In a union, Pydantic has to pick a member, so it checks the class. Nothing fits, so it warns and dumps the object by its own type. You get everything.

In a plain field it doesn't check the class. [The serializer](https://github.com/pydantic/pydantic/blob/v2.14.4/pydantic-core/src/serializers/type_serializers/model.rs) accepts any object that has a `__dict__`, copies the fields it knows, and skips the rest without a word. `A | None` counts as a plain field here.

A Pydantic developer [describes this fallback](https://github.com/pydantic/pydantic/issues/13327) in an issue that's still open today. They're "generally not fond" of it, think it would be hard to remove, and would rather plan a better design for V3. So don't wait for a patch.

`warnings="error"` doesn't save you. It turns the warning into an exception, and the silent cases have no warning to turn. My `Reply` above still returned `{'usage': {}}`.

### The case that warns and loses

Put `Reply` into a union, with the wrong object still inside:

```text Envelope has the field reply: Reply | Error. The dump is {'reply': {'usage': {}}}
PydanticSerializationUnexpectedValue(Expected `Usage` - serialized value may not be as expected [field_name='usage', input_value=Note(text='hello'), input_type=Note])
PydanticSerializationUnexpectedValue(Expected `Error` - serialized value may not be as expected [field_name='reply', input_value=Reply(usage=Note(text='hello')), input_type=Reply])
```

My reading of [the union code](https://github.com/pydantic/pydantic/blob/v2.14.4/pydantic-core/src/serializers/type_serializers/union.rs): it tries each member with checks on, that fails, and it falls back to dumping `Reply` normally. Normally means no checks, so the inner object is emptied.

One more that warns: an iterator in a `list` field. My first JSON dump had both items. The second had `[]`, because the first one used it up.

## Read your warning

^ What the wording tells you
| Wording | What happened | Is data missing? |
|---|---|---|
| Expected `str`, input_type=dict (or any plain type) | The value has another type | Kept as it was |
| Expected `SomeModel`, input_type=dict | Somebody put in a raw dict | Kept |
| Expected `A`, then Expected `B`, same field_name | Wrong model in a union | Kept in my tests |
| Expected `A` on an inner field, input_type is another model, then a line for the outer field | Wrong model inside a union member | **Check it, can be lost** |
| Expected `literal['text']` on `type`, then a long list of classes | A block or item type your SDK doesn't know yet | Kept in my tests |
| Expected 12 fields but got 5 | Fields were deleted from the object | Only what was deleted before the dump |
| Expected `none`, field_name='parsed' | A typed answer in a generic SDK class | Kept |
| failed to get discriminator value | No union member has this tag | Kept |
| Unexpected extra items present in tuple | Tuple longer than its type | Kept |

"Kept" doesn't mean fine. An `int` field that holds a string still holds a string after the dump, and whoever reads your JSON gets it.

## What the real SDKs do

Small models can lie, so I sent made-up replies from a fake provider on my laptop through three SDKs and dumped what came out. No real API was called.

^ anthropic 2.25.0, litellm 1.115.0, openai 3.76.1
| Reply | Warns | Data in the dump |
|---|---|---|
| anthropic, normal message | No | Kept |
| anthropic, content block of an unknown type | Yes | Kept |
| anthropic `messages.parse` | No | **`parsed_output` left out**, raw JSON text kept |
| litellm, normal, tool call, first stream chunk | No | Kept |
| litellm, message replaced by my own model | No | **Lost**, `{}` |
| openai chat, normal, or with an unknown extra field | No | Kept |
| openai chat, list as content, string as token count, object as tool arguments | Yes | Kept |
| openai chat, unknown tool type | Yes | Kept |
| openai `chat.completions.parse` | Yes | Kept, parsed answer included |
| openai `responses.create`, unknown output item | Yes | Kept |
| openai `responses.parse` | No | Kept, parsed answer included |

Look at the two parse rows. OpenAI's chat one warns and keeps your parsed answer. Anthropic's is quiet and leaves it out, because [the class marks the field](https://github.com/anthropics/anthropic-sdk-python/blob/v2.25.0/src/anthropic/types/parsed_message.py) with `exclude=True`. That's on purpose, but if you store `response.model_dump()`, store `response.parsed_output.model_dump()` too.

The script is [sdk_response_dump_check.py](/notes/sdk_response_dump_check.py). It blocks outside traffic and checks the block first.

### The famous LiteLLM one

"Expected 9 fields but got 6: Expected `Message`" is [LiteLLM issue 11759](https://github.com/BerriAI/litellm/issues/11759). LiteLLM deletes optional fields from its own `Message` when they're empty. In [version 1.72.6](https://github.com/BerriAI/litellm/blob/v1.72.6-stable/litellm/types/utils.py) the choices sat in a union, so Pydantic counted the fields and complained.

I put a `Choices` object from 1.115.0 back into that old annotation and got "Expected 12 fields but got 5", with the text still in the dump. LiteLLM deletes those seven only when no value came in for them. **So that warning is noise about empty fields.** In 1.115.0 the field is a plain `list[Choices]` and a normal reply is quiet. It's also unchecked now, which is why my replaced message vanished silently.

^ The issues, as of 25 December 2026
| Issue | State | Note |
|---|---|---|
| [litellm 11759](https://github.com/BerriAI/litellm/issues/11759) | Closed as completed | A [fix](https://github.com/BerriAI/litellm/pull/18972) was merged in January 2026 |
| [litellm 17631](https://github.com/BerriAI/litellm/issues/17631) | Closed as not planned | Its script gave me no warning on 1.115.0 |
| [openai-agents 880](https://github.com/openai/openai-agents-python/issues/880) | Closed | The [linked fix](https://github.com/openai/openai-agents-python/pull/2443) turns the warning off for some dumps |
| [openai-python 2872](https://github.com/openai/openai-python/issues/2872) | Closed | `responses.parse`, fixed in 3.16.2 |
| [openai-python 4287](https://github.com/openai/openai-python/issues/4287) | Open | `chat.completions.parse`, still warns for me on 3.76.1 |

## Compare the object with its dump

[dump_loss_check.py](/notes/dump_loss_check.py) walks both and names what's missing. It needs only Pydantic.

```python in a test, or once per response type
from dump_loss_check import check, compare

for line in check(response):            # dumps it for you
    print(line)
for line in compare(response, row):     # row is the dict or JSON string you stored
    print(line)
```

```text output of the built-in demo
dump: {'message': {}, 'either': {'text': 'hi'}, 'usage': {'tokens': 5}}
LOST     message.body  str in a Note
GONE     either.audio  deleted from the Message before the dump
LOST     usage.cached  int in a DetailedUsage
HIDDEN   raw  exclude=True in the class
```

It prints paths and types, never values, so the output is safer to log. Dict keys are part of the path though, so look out if yours are emails or names. A missing `None` isn't reported, but with `exclude_unset=True` every skipped default counts as `LOST`. A normal LiteLLM reply gave me 10 `GONE` lines, one for each empty field LiteLLM had deleted. Custom serializers show up as `CHANGED`, because it can't know what you meant.

I tested it on 19 cases it should flag and 21 lookalikes it shouldn't, like aliases, enums, dates and `exclude_none`. Then on 3,000 random objects, each dumped as a dict and as JSON: no false alarm on the 6,000 intact dumps, and it noticed every time I removed one part. A `model_serializer` that renames keys will look like a loss, and it stops after 200,000 values and tells you.

## The fix for each cause

- **Wrong model in a field.** Fix the code that puts it there. `validate_assignment=True` on the parent catches `reply.usage = bad`. It doesn't catch `model_copy(update=...)` or `model_construct`. And `Reply.model_validate(reply)` won't notice either, because Pydantic [trusts existing instances](https://docs.pydantic.dev/latest/concepts/models/) by default. `Reply.model_validate(vars(reply))` did raise, but it only rechecks the top level. One model deeper, my wrong object got through again.
- **Subclass with extra fields.** This is [documented](https://docs.pydantic.dev/latest/concepts/serialization/), and it protects you from leaking a `password` field. If you want the fields, set `polymorphic_serialization=True` in the base class config (2.13 or newer), or annotate with `SerializeAsAny[Usage]`. For a standard library dataclass that config did nothing in my test, `SerializeAsAny` worked. Polymorphic only helps with subclasses. My unrelated wrong model still came out as `{}`.
- **New key in a TypedDict.** Add the key, or put `__pydantic_config__ = ConfigDict(extra="allow")` in the TypedDict. Validation drops unknown keys too, so check there first.
- **Deleted field.** Don't `del` it. Keep it and dump with `exclude_none=True`.
- **Raw dict or wrong scalar.** Validate the input, or make the type honest: `str | list[Part]` if the provider really sends both.
- **Appended to a default list.** Assign it: `m.items = [*m.items, x]`. Pydantic marks a field as set when you assign it, and an append isn't an assignment.
- **NaN.** In JSON, `nan` and `inf` become `null` with no warning. `ser_json_inf_nan="strings"` in the config keeps them.

`serialize_as_any=True` on the dump brought the data back in every losing row except the append. I'd use it to find a loss, not leave it on: it applies to every value, and that includes the password field.

## When silencing is fine

It's fine when you've run the comparison on that response type, nothing is lost, and the odd type comes from a library you don't control. Then turn it off for that one call:

```python only this dump
data = response.model_dump(warnings=False)
```

A global `warnings.filterwarnings("ignore", category=UserWarning, module="pydantic")` works, but it hides the next real mismatch as well. A filter on "Expected 9 fields but got 5", suggested in the LiteLLM thread, can't match, because the message starts with "Pydantic serializer warnings". I tried it with that kind of pattern and it still warned.

Silence hides a loss in the nested case, where the warning was the only hint you had. In all the quiet rows there's nothing to silence.

Also, one line in your log can be many dumps. With Python's default filter, five identical bad dumps gave me one warning.

## Other Pydantic versions

I ran only 2.14.4. The rest I read in the source and the [changelog](https://github.com/pydantic/pydantic/blob/v2.14.4/HISTORY.md):

- **The silent fallback is old.** The same `__dict__` line is in the code behind [2.0](https://github.com/pydantic/pydantic-core/blob/v2.0.1/src/serializers/type_serializers/model.rs), 2.4, 2.5.3, 2.9.2, 2.11.7 and 2.12.5.
- **2.9** added the value to the message. 2.9.2 fixed warnings for unions.
- **2.12** added `field_name`. If yours has none, you're probably on an older version, or it's a kind of message that never has one.
- **2.13** added `polymorphic_serialization`, warns about tuples that are too short, and stops trying every union member when the tag already picked one.

## Limits

- One Pydantic version, 23 cases I chose, made-up replies. Your provider can send shapes I didn't think of.
- LiteLLM 1.72.6 wasn't on my machine. I read its source and rebuilt the shape with today's classes.
- I didn't test FastAPI, which dumps responses for you with its own settings.

## Sources

- [Pydantic docs: serialization](https://docs.pydantic.dev/latest/concepts/serialization/)
- [Pydantic docs: models](https://docs.pydantic.dev/latest/concepts/models/)
- [Pydantic 2.14.4: model serializer](https://github.com/pydantic/pydantic/blob/v2.14.4/pydantic-core/src/serializers/type_serializers/model.rs)
- [Pydantic 2.14.4: union serializer](https://github.com/pydantic/pydantic/blob/v2.14.4/pydantic-core/src/serializers/type_serializers/union.rs)
- [Pydantic changelog](https://github.com/pydantic/pydantic/blob/v2.14.4/HISTORY.md)
- [pydantic issue 13327](https://github.com/pydantic/pydantic/issues/13327)
- [LiteLLM issue 11759](https://github.com/BerriAI/litellm/issues/11759)
- [LiteLLM 1.72.6 types](https://github.com/BerriAI/litellm/blob/v1.72.6-stable/litellm/types/utils.py)
- [openai-python issue 4287](https://github.com/openai/openai-python/issues/4287)
- [anthropic-sdk-python 2.25.0: parsed message](https://github.com/anthropics/anthropic-sdk-python/blob/v2.25.0/src/anthropic/types/parsed_message.py)
