---
name: The agent that wipes fields nobody mentioned
kind: Debugging
short: You asked for a new email and the phone number vanished. I ran one tool through 22 Python and 6 Node setups, and tested five ways to write the update tool.
metaTitle: AI Agent Overwrites Fields with Null: Why, and the Fix
metaDesc: OpenAI strict mode makes every optional tool argument required, so models send null for fields nobody mentioned. Schemas from 8 libraries, tested fix.
h1: Why your AI agent blanks out fields nobody asked it to change
published: 2026-12-26
updated: 2026-12-26
order: 74
group: Engineering
services: llm-application-development, ai-automation
related: mcp-input-should-be-a-valid-list-json-string, pydantic-dict-field-empty-structured-output, agent-tool-raises-exception-crash-or-message, undo-ai-agent-changes-crm-records-restore-window, ai-agent-overwrote-colleague-change-crm-last-write-wins
---

Your update tool probably writes every argument it gets, where `None` means two things: "not mentioned" and "clear this". OpenAI's strict mode makes that worse. It marks every optional argument as required, so the model has to send something, often null or an empty string, for fields nobody talked about. Turning strict off isn't enough if your defaults are `None`. Ignore nulls and blanks, and let the model clear a field only by naming it in a separate `clear_fields` list.

## One email change, one lost phone number

This is OpenAI Agents SDK 0.30.0 with default settings. The customer is made up, and a fake LLM on my laptop sends the shortest call the schema allows.

```text "change the email to new@example.com"
before {'email': 'old@example.com', 'phone': '+1 202-555-0143', 'language': 'de'}
call   {"customer_id": "c_1", "email": "new@example.com", "phone": null, "language": "en"}
after  {'email': 'new@example.com', 'phone': None, 'language': 'en'}
```

The tool is what most people would write:

```python
def update_customer(customer_id: str, email: str | None = None,
                    phone: str | None = None, language: str = "en") -> str:
    record.update(email=email, phone=phone, language=language)
```

The phone is gone, and a German customer now speaks English. No error anywhere.

People do run into this. In [a Palantir forum thread](https://community.palantir.com/t/agent-deleting-other-fields/6101) from February, an agent changes one of a dozen optional fields and the others get deleted. Better prompting didn't reliably fix it. The thread doesn't say what the model sent, so I can't tell if strict mode was involved.

## What strict mode demands

[OpenAI's docs](https://developers.openai.com/api/docs/guides/function-calling) say it in one line: "All fields in `properties` must be marked as `required`." An optional value stays in `required` and gets `null` as an allowed type. So the model can't leave a field out. It can only choose what to put there.

You can get this without asking for it. If you leave out `strict`, Chat Completions stays non-strict, but the Responses API will "attempt to normalize your schema into strict mode when possible".

Claude is different. `strict: true` there makes inputs follow your schema, and [the schema rules](https://platform.claude.com/docs/en/build-with-claude/structured-outputs/schema-rules) allow optional properties. The same page still recommends making everything required and allowing null, to avoid losing values. For an update tool, that advice brings you right back here.

## What each framework really sends

I registered the tool above everywhere and read the request on the wire.

^ Same tool, 25 December 2026. "Left out" and "null" describe the shortest call the schema allows
| Setup | strict in the request | Required besides the ID | Phone in the call |
|---|---|---|---|
| Anthropic SDK 2.25.0, tool runner | not sent | none | left out |
| Anthropic SDK, `strict=True` | true | none | left out |
| Google Gen AI SDK 3.12.0 | not sent | none | left out |
| Instructor 1.18.0, `TOOLS` and `TOOLS_STRICT` | not sent | none | left out |
| LangChain 1.7.1 agent, chat | not sent | none | left out |
| LangChain 1.7.1 agent, Responses | false | none | left out |
| LangChain agent, `strict=True`, both APIs | true | **all** | **null** |
| LiveKit Agents 1.9.7, Python, `inference.LLM` | true | **all** | **null** |
| LiveKit Agents 1.12.1, Node | not sent | `language` | left out |
| LiveKit Agents, Node, `strictToolSchema`, `.nullish()` | true | **all** | **null** |
| OpenAI Agents SDK 0.30.0, function tool, both APIs | true | **all** | **null** |
| OpenAI Agents SDK, `strict_mode=False` | false | none | left out |
| OpenAI Agents SDK, MCP tool | false | none | left out |
| OpenAI Agents SDK, MCP, `convert_schemas_to_strict` | true | **all** | **null** |
| OpenAI Python 3.76.1, `pydantic_function_tool` | true | **all** | **null** |
| OpenAI Node 6.49.0, `zodFunction`, `.nullish()` | true | **all** | **null** |
| Pydantic AI 2.84.0, chat | not sent | none | left out |
| Pydantic AI 2.84.0, Responses | false | none | left out |
| Pydantic AI, `strict=True`, both APIs | true | **all** | **null** |

LangChain agents run on LangGraph, version 1.3.6 here, and I had langchain-openai 1.8.11. With plain `.optional()` in zod, both strict Node setups refuse to send anything. The error asks for `.nullable()`, and adding it gets you the null.

Your versions may differ. [strict-required-fields.py](/notes/strict-required-fields.py) and [strict-required-fields.mjs](/notes/strict-required-fields.mjs) print this table for what you have installed. No API key needed.

### Defaults that aren't null

`language: str = "en"` is a trap of its own. Under strict it's required, and in most setups null isn't allowed:

- **LangChain, OpenAI Agents function tools, both OpenAI helpers:** the model sees `"default": "en"` and has to send a string.
- **Pydantic AI:** the default is removed from the strict schema. The model has to send a language and never learns that `en` was your default.
- **LiveKit:** null is allowed, and the SDK turns it back into `en`.

Without strict, Python fills in `en` when the model leaves it out. So your tool overwrites the language either way. An update tool shouldn't have defaults other than `None`.

### MCP tools in the OpenAI Agents SDK

They stay non-strict unless you set `convert_schemas_to_strict`. Since [0.29.0](https://github.com/openai/openai-agents-python/releases/tag/v0.29.0), from 21 December, the SDK removes the nulls it forced before calling your server. In my run, a server with a plain `"type": "string"` never saw the phone. But if your schema already allowed null, which is what `str | None` publishes, the null goes through as a real value.

## How often does a real model do this?

I didn't measure that. My fake LLM shows what the schema forces and nothing else. Others have looked:

- A LangChain maintainer [tested two OpenAI models](https://github.com/langchain-ai/langchain/issues/35837#issuecomment-7295435650) on the Responses API. With `strict` left out, an optional text parameter was filled in all 12 runs. With `strict=False`, in none of 12. Null wasn't allowed in that schema, so it couldn't show up. If a parameter had a default, the models mostly sent it. If not, they made up a value, usually `""`.
- In [an OpenAI forum thread](https://community.openai.com/t/strict-json-schema-nullable-fields-come-back-as-instead-of-null/1427823) from December, someone counted around 20 of 50 documents with `""` where null belonged. That's data extraction with gpt-4o-mini, not a tool call, and it's their own count.

So expect `""` as well as null. An `if value is not None` check lets an empty string through.

## The fixes, on the same three cases

I wrote the tool five ways and ran each through LangChain, OpenAI Agents and Pydantic AI, strict on and off, on the Responses API. All three gave the same result every time. Here `language` defaults to `None`.

^ What happens to the record. With strict off, the fake LLM leaves out whatever nobody mentioned
| How the tool decides | Strict on, change email | Strict on, model fills in empty text | Strict on, remove phone | Strict off, change email | Strict off, remove phone |
|---|---|---|---|---|---|
| Writes everything | **wipes phone, language** | **wipes phone, language** | **wipes email, language** | **wipes phone, language** | **wipes email, language** |
| Ignores `None` | right | **wipes phone, language** | phone stays | right | phone stays |
| `MISSING` sentinel | **wipes phone, language** | **wipes phone, language** | **wipes email, language** | right | right |
| `model_fields_set` | **wipes phone, language** | **wipes phone, language** | **wipes email, language** | right | right |
| `clear_fields` list, blanks ignored | right | right | right | right | right |

**Strict off alone changes nothing.** Look at the first row. The model leaves the phone out, Python fills in `None`, and your code writes it.

**Ignoring nulls is the quick fix,** and you lose the ability to clear a field. The user says "delete my phone number", the tool says "saved", and the number is still there.

**Sentinels only work with strict off.** Pydantic has [`MISSING`](https://pydantic.dev/docs/validation/latest/concepts/types/) for "no value was provided", stable since 2.14. You can also take one Pydantic model as the argument and use `model_dump(exclude_unset=True)`. With strict off, both arrived intact in the Anthropic SDK, LangChain, the MCP Python SDK, OpenAI Agents and Pydantic AI. Google's SDK crashed on `MISSING` but was fine with the model. LiveKit in Python is always strict with `inference.LLM`, so there both saw null as if someone had sent it.

What you give up with strict off is the guarantee. OpenAI calls non-strict arguments "best effort", so wrong types and missing fields are possible and your validation has to catch them. And nothing stops the model from sending a null anyway.

**`clear_fields` works in both modes,** because clearing is now something the model has to say out loud.

## The version I'd ship

```python
from typing import Literal
from safe_update import safe_update

def update_customer(customer_id: str, email: str | None = None,
                    phone: str | None = None, language: str | None = None,
                    clear_fields: list[Literal["email", "phone"]] | None = None) -> str:
    """Update a customer. A field that is null stays as it is.

    To empty a field, put its name in clear_fields. Only do that if the user asked for it.
    """
    patch = safe_update({"email": email, "phone": phone, "language": language},
                        clear_fields, clearable={"email", "phone"})
    if not patch:
        return "Nothing to change."
    db.update(customer_id, **patch)
    cleared = ", ".join(clear_fields or []) or "nothing"
    return f"Wrote: {', '.join(patch)}. Cleared: {cleared}."
```

[safe_update.py](/notes/safe_update.py) is one small function, standard library only:

- `None`, `""`, blank text and empty lists or dicts never reach the patch.
- `0` and `False` do, because they're real values. If your model fills numbers with 0, use a minimum in the schema.
- A field is cleared only if it's in `clear_fields` and you listed it as clearable.
- Setting and clearing the same field raises a `ValueError` that says what's wrong. When I tried it, LangChain and Pydantic AI ended the run, and OpenAI Agents only told the model "An error occurred while running the tool". So catch it and [pass the text on yourself](/notes/agent-tool-raises-exception-crash-or-message).
- It doesn't catch the text `"null"` or `"N/A"`. Somebody's surname could be Null, so that's your call.

It has 14 tests. I broke the code in 18 ways and they caught 15. The other three only change an error text, or how Python tuples and sets are treated, and JSON arguments don't contain those. [null-fixes.py](/notes/null-fixes.py) runs the comparison above, if you put it next to the other two Python files.

Two more things:

1. **Write the rule into the tool description.** In [a paper from November](https://arxiv.org/abs/2611.41768), spelling out what an omitted or null field means raised accuracy by about 40 points when the rule was an unusual one. The same paper tried two interfaces with explicit operations on one small model. On top of the written rules they gained another 5.8 and 6.7 points, below the 8 the authors had set as their bar. So `clear_fields` protects your data from nulls and blanks. A made-up value still gets written, and I can't promise it makes the model smarter.
2. **Return what was cleared.** GitLab [planned the same](https://gitlab.com/gitlab-org/gitlab/-/issues/621520) for its MCP tools: "Also cleared: labels, assignees". Then the damage at least gets noticed.

If your tool forwards arguments to an API, drop the nulls before the request. In [JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396), null means "remove this".

## The issues behind this, checked today

^ State on 25 December 2026
| Issue | State |
|---|---|
| [LangChain 35837](https://github.com/langchain-ai/langchain/issues/35837), Responses API turns strict on | Closed as not planned on 25 November. But since langchain-openai 1.8.8, from 7 December, [it sends `strict: false`](https://docs.langchain.com/oss/python/integrations/chat/openai) |
| [OpenAI Agents 3733](https://github.com/openai/openai-agents-python/issues/3733), optional fields marked required | Closed in July as intended. The advice there is `strict_mode=False` |
| [OpenAI Agents 4390](https://github.com/openai/openai-agents-python/issues/4390), defaults rejected on Azure | Closed as not planned on 31 August, after going stale. A maintainer couldn't reproduce it on OpenAI's own API |
| [OpenAI Agents 6801](https://github.com/openai/openai-agents-python/issues/6801), optional MCP arguments become mandatory | Closed on 20 December, fixed in 0.29.0 |

If you're on langchain-openai older than 1.8.8 and use the Responses API, update or pass `strict=False`.

## What I didn't check

- No real model and no real API. Whether OpenAI accepts each of these schemas is a separate question.
- One version of each library, one flat tool. Nested objects can behave differently.
- What OpenAI does when `strict` is left out on the Responses API. I only have their docs and the LangChain test for that.

## Quick answers

### Can I fix this with a better prompt?

Not under strict mode. The model has to send a value for every field, so the best a prompt can do is get you null, or a repeat of the old value if the model happens to know it. What null does to the record is decided in your code.

### Should I turn strict mode off for all tools?

No. For a search or a lookup, a null filter is usually harmless and the type guarantee is useful. The trouble is with tools that write, where null and "not mentioned" must not end up the same.

### Is null the same as leaving the argument out?

In JSON, no. In a Python function with `phone=None`, yes, and that's where the difference gets lost.

## Sources

- [OpenAI docs: function calling, strict mode](https://developers.openai.com/api/docs/guides/function-calling)
- [Claude docs: structured outputs schema rules](https://platform.claude.com/docs/en/build-with-claude/structured-outputs/schema-rules)
- [LangChain docs: ChatOpenAI strict mode](https://docs.langchain.com/oss/python/integrations/chat/openai)
- [LangChain issue 35837, maintainer's test](https://github.com/langchain-ai/langchain/issues/35837#issuecomment-7295435650)
- [OpenAI Agents SDK 0.29.0 release notes](https://github.com/openai/openai-agents-python/releases/tag/v0.29.0)
- [OpenAI Agents SDK issue 6801](https://github.com/openai/openai-agents-python/issues/6801)
- [OpenAI forum: nullable fields come back as empty text](https://community.openai.com/t/strict-json-schema-nullable-fields-come-back-as-instead-of-null/1427823)
- [Palantir forum: agent deleting other fields](https://community.palantir.com/t/agent-deleting-other-fields/6101)
- [Pydantic docs: the MISSING sentinel](https://pydantic.dev/docs/validation/latest/concepts/types/)
- [Šuppa and Kopčan, Absence Conventions in Stateful Tool Use, 2026](https://arxiv.org/abs/2611.41768)
- [RFC 7396: JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396)
