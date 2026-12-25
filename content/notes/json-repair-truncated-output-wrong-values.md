---
name: Repaired, valid and wrong
kind: Experiment
short: I cut JSON after every character and gave the pieces to five repair and partial-JSON libraries. A half-written 12500 comes back as 125, and nothing complains.
metaTitle: json_repair on Truncated LLM JSON: Valid but Wrong
metaDesc: I cut JSON at every character and tested json_repair, jsonrepair, jiter and partial-json. What comes back wrong, and a guard that doesn't guess.
h1: Repairing cut-off JSON gives you valid JSON with wrong values
published: 2026-12-26
updated: 2026-12-26
order: 27
group: Engineering
services: llm-application-development, ai-automation
related: llm-stream-cut-off-no-error, extraction-accuracy-fresh-samples, llm-failover-lost-tool-calls, trim-chat-history-tool-use-without-tool-result, pydantic-field-constraints-structured-output-by-sdk, ai-agent-tool-call-long-id-last-digits-wrong, mcp-input-should-be-a-valid-list-json-string, claude-reply-cut-off-default-max-tokens-by-framework, langchain-with-structured-output-returns-none-no-error
---

Don't run a tool on JSON that was cut off and then repaired. If the model was halfway through writing `12500`, `json_repair`, `jsonrepair`, `partial-json`, `partial_json_parser` and `jiter` in partial mode all hand you a normal-looking `125`. When I cut sample JSON inside its numbers, they returned a wrong number 80% to 100% of the time. Check the finish signal first. If you have to use a cut document, keep only the fields whose end arrived.

```python the whole problem in one line
>>> json_repair.loads('{"order_id":"A-10442","notify":false,"amount":125')
{'order_id': 'A-10442', 'notify': False, 'amount': 125}      # the model was writing 12500
```

Nobody did anything stupid here. The text says 125. No parser can know there were two more digits coming, so the question is what it does with that doubt: guess, drop the field, or raise.

## What I tested

Eight made-up documents: four tool calls (refund, booking, email, stock change) and four extraction results (invoice, people, call summary, sensor). I cut each one after every character, which gives 1,390 pieces, and compared what came back with the full document.

**What counts as wrong:** a value that differs from the one in the full document. Missing fields don't count, because after a cut something is always missing. A half string gets its own column, since it's exactly what you want for a live preview and a problem only if you treat it as final.

^ What came back from 1,390 cuts. Synthetic documents, default settings unless the row says otherwise. jiter raises unless you turn partial mode on
| Parser | Raises | Right so far | Half a string | Wrong number | Made up or garbled |
|---|---|---|---|---|---|
| [finished_fields.py](/notes/finished_fields.py), my guard | 0 | 1,390 | 0 | 0 | 0 |
| `jiter`, `partial_mode=True` | 0 | 1,322 | 0 | **68** | 0 |
| `jiter`, `'trailing-strings'` | 0 | 919 | 403 | **68** | 0 |
| `json_repair` | 0 | 669 | 386 | **80** | 255 |
| `json_repair`, `strict=True` | 213 | 653 | 386 | **80** | 58 |
| `jsonrepair` | 8 | 304 | 394 | **85** | 599 |
| `partial-json` | 0 | 917 | 403 | **70** | 0 |
| `partial-json`, `OBJ \| ARR` | 0 | 1,390 | 0 | 0 | 0 |
| `partial_json_parser` | 0 | 906 | 403 | **81** | 0 |
| `partial_json_parser`, `OBJ \| ARR` | 0 | 1,390 | 0 | 0 | 0 |

`json.loads` raised on all 1,390.

These counts belong to my documents. Longer strings mean more half strings, more numbers mean more wrong numbers. So look at what happens in each spot, because that part carries over:

^ What you get, by what the model was writing when it got cut
| Cut inside | `json_repair` | `jsonrepair` | `jiter`, `partial-json`, `partial_json_parser` |
|---|---|---|---|
| a number, `12500` at `125` | `125` | `125` | `125` |
| a number, `18.5` at `18.` | `18.0` | `18.0` | field dropped, or `18` in `partial_json_parser` |
| a number, `1.5e-4` at `1.5` | `1.5`, ten thousand times too big | same | same |
| a string | the half string | the half string | the half string. `jiter` drops it with `partial_mode=True` |
| `false`, at `fal` | the string `'fal'` | the string `"fal"` | `false`. `jiter` drops it |
| right after `"amount":` | `''` | `null` | field dropped |
| a key, `"amount"` at `"amo"` | nothing, or `['amo']` if it's the first key | `"amo": null` | nothing |

`false` from `fal` is fair. Only one JSON word starts that way, so it isn't a guess.

## The loud mistakes are fine, the quiet one isn't

The last column of the first table looks scary, but it's mostly harmless. A field called `amo`, or the string `'fal'` where a boolean should be, dies at any decent schema check. A shortened number has the right name and the right type. The exception is the `''` that `json_repair` makes up for a field that hasn't started: if that field is a string, it fits.

So I ran a strict check on every result: all fields required, types must match. Of the wrong numbers, only four per library got through. All four were in the refund call, where `amount` is the last field. Everywhere else a required field was missing. So a schema with required fields is a really good filter with one hole in it, and the hole is the last field. Optional fields make it bigger.

Half strings go through the same hole. None of my eight documents ends in a string, so that count doesn't show it. When I moved `reason` to the end of the refund call, `"Arr"` and even `""` passed the strict check.

The second thing a schema lets through is a short list. Cut a list of three people after the first one and you have a perfectly valid list of one person. My guard does this more than the others when the whole document is a list (192 cuts, against 9 to 16), because it leaves out the record that's still open. That's why it also tells you that something was still open.

`json_repair` can return a log of its repairs with `logging=True`. That catches the half strings: all 386 had something in the log. For the wrong numbers, 44 of 80 came with an empty log. The other 36 logged something else, like a missing `]`. `strict=True` didn't help with numbers either, and to be fair, its README promises errors for structural problems like missing colons, not for cuts.

## This isn't a bug in the parsers

Three of the five say what they're doing, and the other two were built for something else:

- **`jiter`** spells it out in [its docs](https://pydantic.dev/docs/jiter/python/partial/): "A number at the very end is kept", so it "may be the first digits of a longer one". They also tell you to parse a last time with `partial_mode` off once the stream has ended.
- **`partial-json` and `partial_json_parser`** are made for streaming to a screen, and have a switch for exactly this. The [README](https://github.com/promplate/partial-json-parser-js) says types you don't allow only appear "after its completion can be ensured". Pass `Allow.OBJ | Allow.ARR` and both had zero wrong values in my test. It's just not the default.
- **`json_repair`** is for JSON the model wrote badly. Its [README](https://github.com/mangiucugna/json_repair) lists "truncated values" as something it fixes, and says it fills in missing values with defaults like `""` or null.
- **`jsonrepair`** lists "Repair truncated JSON" in [its README](https://github.com/josdejong/jsonrepair), next to missing quotes and trailing commas.

The trouble starts when the preview or the typo fixer ends up in front of a tool. Agent frameworks had this in the last two months: [Langroid](https://github.com/langroid/langroid/issues/1291) could refund 10 instead of 1000, and [BeeAI](https://github.com/i-am-bee/beeai-framework/issues/2149) could write half a report to a file. In both reports the finish reason said `length`, the tool call went through `json_repair` anyway, and the tool ran. Both were found with fake servers, and both are closed now.

The idea that "a half number is a lie" isn't mine. [This post](https://dev.to/stepinto/a-partial-json-parser-you-can-npm-install-39no) about a small npm parser makes the point well, for streaming UIs. And OpenAI's Node SDK carries its own copy of `partial-json` with [partial numbers switched off](https://github.com/openai/openai-node/blob/master/src/_vendor/partial-json-parser/parser.ts).

## The safe order

```diagram Repair comes last, and only for typos
 finish signal says done?  ── no ──►  don't act. ask again, or keep finished fields
        │ yes
        ▼
 json.loads works?         ── yes ─►  schema check, then run
        │ no
        ▼
 every { [ " closed?       ── no ──►  it was cut after all. same as above
        │ yes
        ▼
 repair, schema check, then run
```

The finish signal has a different name in every API. I have [a table and a stream guard](/notes/llm-stream-cut-off-no-error) for that in another note, so here it's just a string.

The third box is there because the signal can be wrong. [One vLLM report](https://github.com/vllm-project/vllm/issues/53269) from August, on 0.27.0, shows streamed calls cut by `max_tokens` coming out as `finish_reason: "tool_calls"`.

[finished_fields.py](/notes/finished_fields.py) has both halves, standard library only:

```python for anything that acts
import json_repair
from finished_fields import read_args, finished

args = read_args(text, finish_reason, repair=json_repair.loads)
```

```text what it says to a cut, an honest one and a lying one, and to a typo
Unfinished: the model didn't finish: 'length'
Unfinished: finish says 'stop', but the JSON is cut: ...'2","notify":false,"amount":125'
{'order_id': 'A-10442', 'amount': 12500}        # had a trailing comma, repaired
```

I gave it all 1,390 cuts with a finish signal that lied. It refused every one. Then I broke the documents first (trailing comma, Python's `True` and `None`, a code fence, keys without quotes) and cut those everywhere too, with `json_repair` as the fixer. None of the cut ones came out wrong.

## Keep the finished part

Throwing everything away hurts when it's a long extraction and 40 of 50 records are fine. A value is finished when you've seen what comes after it. A comma or a closing bracket is proof. The end of the text isn't.

```python for extraction, drafts and previews
>>> cut = '{"invoice": "INV-7", "lines": [{"item": "beans", "qty": 24}, {"item": "filters", "qty": 10'
>>> fields, open_at = finished(cut)
>>> fields, open_at
({'invoice': 'INV-7'}, 30)
>>> finished(cut, open_at)                    # look inside the list that's still open
([{'item': 'beans', 'qty': 24}], 61)
```

`open_at` is where the first unfinished value starts. If it isn't `None`, the document isn't complete, and that has to travel with the data: save the record as partial, or ask the model for the rest. In JavaScript, `parse(text, Allow.OBJ | Allow.ARR)` gives you nearly the same, but the last record can come back with fields missing, and it doesn't tell you that anything was open.

Don't run a tool on finished fields, not even if all the required ones are there. The missing one could be `dry_run`.

## Limits

- Eight synthetic documents. No model wrote them, and I don't know how often your model gets cut.
- Models stop between tokens, not characters. I ran it again with cuts only at token boundaries (`o200k_base`, 503 cuts). Same pattern: 36 fell inside a number, and the libraries without `OBJ | ARR` got 19 to 36 of those wrong, so 53% to 100%. `12500` is two tokens there, `125` and `00`.
- One version each, on Python 3.12 and Node 24: `jiter` 0.21.0, `json-repair` 0.63.5, `jsonrepair` 3.15.0, `partial-json` 0.1.7, `partial-json-parser` 0.2.1.1.post7. All are the latest today except `json-repair`, which is at 0.64.10. I read its new number code: half exponents like `1e` are handled better, and `125` at the end still takes the same path. I didn't run it.
- `stream_stable=True` in `json_repair` changed nothing for numbers.
- **Repair can also get a whole document wrong.** With keys without quotes, `json_repair` 0.63.5 turned `{lat:-33.8688,lon:151.2}` into `{'lat': '33.8688', 'lon': 151.2}`. The minus is gone and the number is a string. In my test with unquoted keys, 3 of the 8 uncut documents came back with numbers turned into strings, two of them without the minus. A schema that quietly converts strings to numbers would accept that, so keep the types strict after a repair.
- The bracket check only understands clean double-quoted strings. A `}` inside a single-quoted string, a comment or a string with unescaped quotes can fool it, and then a cut document gets repaired. That needs a wrong finish signal too.
- If a key appears twice, `finished()` gives you the one that arrived so far.

[json-cut-test.py](/notes/json-cut-test.py) prints the tables, and you should put your own payloads in it. [json-cut-results.csv](/notes/json-cut-results.csv) has every cut and what each parser did with it.

```bash
pip install json-repair jiter partial-json-parser
npm install jsonrepair partial-json
python json-cut-test.py --csv my-results.csv     # needs finished_fields.py next to it
```

## Quick answers

### Is json_repair safe to use on LLM output?

For typos in a finished answer, yes, with a strict schema check behind it. For an answer that was cut off, only if you treat the result as a preview. It returns a shortened last number or string without raising.

### Does a JSON schema or Pydantic catch truncated values?

Mostly. It catches missing required fields and wrong types. It can't catch a last number that lost some digits, a last string that stops early, or a list with fewer items than there should be.

### Should I just raise max_tokens?

It makes cuts rarer. It doesn't change what happens when one comes, so check the finish signal anyway.

## Sources

- [jiter docs: partial JSON](https://pydantic.dev/docs/jiter/python/partial/)
- [json_repair README](https://github.com/mangiucugna/json_repair)
- [jsonrepair README](https://github.com/josdejong/jsonrepair)
- [partial-json README, JavaScript](https://github.com/promplate/partial-json-parser-js)
- [partial-json-parser README, Python](https://github.com/promplate/partial-json-parser)
- [openai-node: vendored partial JSON parser](https://github.com/openai/openai-node/blob/master/src/_vendor/partial-json-parser/parser.ts)
- [langroid issue 1291: cut-off tool call still executed](https://github.com/langroid/langroid/issues/1291)
- [beeai-framework issue 2149: cut-off tool call repaired and executed](https://github.com/i-am-bee/beeai-framework/issues/2149)
- [vLLM issue 53269: truncated tool call reported as finished](https://github.com/vllm-project/vllm/issues/53269)
- [A partial JSON parser you can npm install](https://dev.to/stepinto/a-partial-json-parser-you-can-npm-install-39no)
