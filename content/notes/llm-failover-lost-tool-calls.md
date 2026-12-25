---
name: Failover that loses tool calls
kind: Debugging
short: The backup model answered, the text read fine, and every tool call was gone. One made-up deployment name was enough.
metaTitle: LiteLLM Fallback Drops Tool Calls and Streaming: the Fix
metaDesc: A LiteLLM fallback can return perfect text and drop every tool call, or stop streaming. How to reproduce it, fix it and spend your retry budget.
h1: The failover worked, and lost every tool call
published: 2026-12-23
updated: 2026-12-23
order: 4
group: Engineering
services: llm-application-development, voice-ai-agents, architecture-review
related: llm-sdk-default-timeouts-retries, llm-stream-cut-off-no-error, voice-agent-latency-wrong-span, agent-tests-that-pass-without-testing, ai-voice-agent-uptime-sla-what-vendors-commit-to, trim-chat-history-tool-use-without-tool-result, agent-tool-raises-exception-crash-or-message, input-tokens-include-cached-tokens-by-sdk
---

Give LiteLLM a deployment name it doesn't know, and `stream=True` on the Responses API quietly becomes one big non-streaming request that gets chopped into a fake stream. Backups are where those names live. On versions up to 1.83 the fake stream carried the text and dropped every tool call. From 1.84 the tool calls are back, but the reply still arrives all at once at the end. One line, `register_model()`, fixes both.

## What it looks like

You add a fallback. You kill the main provider to test it. The agent says "Sure, let me look that order up for you." Status 200, no errors, nice sentence. Then nothing happens, because the lookup was a tool call and nobody received it.

Unit tests won't show it if they mock the client library, because the bug lives in the client library. A person listening won't notice either, until the order never gets looked up.

I rebuilt it with a fake provider on my laptop. It always answers with one sentence and one tool call. Same request, same model behind it, only the name changes. There's no real failover in the script, because calling LiteLLM directly with that name is enough to trigger it:

^ LiteLLM 1.80.0, Responses API, stream=True. The fake provider takes about 0.6 seconds to answer.
| Model name | Provider was asked to stream | First text after | Tool calls the agent saw |
|---|---|---|---|
| `gpt-4.1` | yes | 61 ms | `get_order` |
| `gpt-4.1-backup-eu` | **no** | 573 ms | **none** |
| `gpt-4.1-backup-eu`, registered first | yes | 58 ms | `get_order` |

And the events that came out:

```text events from the unknown name
response.output_text.delta   x 10
response.completed           x 1
```

No `response.output_item.done`, which is where an agent loop normally picks up a finished tool call.

## Why it happens

```diagram What LiteLLM decides for you
 responses(model="openai/gpt-4.1-backup-eu", stream=True)
        │
        ▼
 is this name in the model map?
        │ no
        ▼
 "not found" is treated as "can't stream"
        │
        ▼
 ask the provider WITHOUT stream ──► wait for the whole answer
        │
        ▼
 cut the text into 5-character pieces and replay them as a stream
```

That path is there for a good reason: some models really can't stream. The trouble is the guess for names it has never seen, and a fallback is exactly where you use a name it has never seen.

It's a known bug. It was reported in [February 2026](https://github.com/BerriAI/litellm/issues/21090) and closed as stale in May. I went through the source at a few versions to see what changed:

^ The same path at different versions
| Version | Unknown name | Tool calls in the fake stream |
|---|---|---|
| 1.80.0 (ran it) | fake stream | lost |
| 1.83.x (read the source) | fake stream | lost |
| 1.84.0 (read the source) | fake stream | included |
| 1.115.0, December 2026 (read the source) | fake stream | included |

So upgrading gets your tools back. You still lose streaming, and nothing tells you. [This issue](https://github.com/BerriAI/litellm/issues/37800), open as I write, is from a team whose time to first token turned into the full generation time in production because of a custom deployment name.

If you go through LiteLLM's Router or proxy, it depends on your config. The Router registers deployment names itself, and according to that issue it goes wrong when `custom_llm_provider` is set explicitly, which is how deployments saved in the database usually look. A small test config can work fine and hide it. I only ran the direct call, so check yours.

## The fix, and a check that keeps it fixed

Tell LiteLLM what your deployment is, at startup, with the same settings as the model behind it:

```python do this once, before the first request
import litellm

for deployment, model in {"gpt-4.1-backup-eu": "gpt-4.1"}.items():
    litellm.register_model({f"openai/{deployment}": {**litellm.model_cost[model]}})
```

Only copy settings from the model that's really behind that name. If the backup is a different model, look up its own entry. On the LiteLLM proxy, setting `base_model` in the config doesn't fix this, which is what the open issue is about.

Then test the thing you care about, which is events. For every deployment in the chain, main and backups:

1. Send a prompt that must trigger a tool call.
2. Assert that the tool call arrives through your real streaming code.
3. Assert that its arguments parse and match your schema. The same open model gave valid arguments 100% of the time on its maker's own API and [83% to 87% on some other hosts](https://github.com/MoonshotAI/K2-Vendor-Verifier), in a test from November 2025.
4. Send it a conversation that already contains a *failed* tool call, and check that the backup reacts to the failure. Error flags get lost in translation between APIs.
5. Assert that the first text shows up well before the last. A fake stream delivers everything in one burst.

That test needs no outage. It just needs you to call the backup directly once in a while.

## Forcing a failover is harder than it sounds

Most obvious ways of forcing one don't test what you think:

- **A very short timeout** kills the backup too, if both share the setting.
- **A made-up model name** often dies in your own config validation, so no request ever leaves.
- **A name your config accepts but the provider doesn't have** gives a real 404 at request time. That one goes through the whole fallback path.
- **A fake provider on localhost** is the one I'd use, because it can fail in every way you need.

Test at least these two. **A plain 500,** because that's the common one: in [156 serious incidents at Microsoft](https://arxiv.org/abs/2511.07424), about 74% showed up as a 500 and about 10% as a timeout. And **an answer that never starts,** because that's the one your error handling won't notice.

## A backup in the same building

`gpt-4.1-backup-eu` is a second address at the same company. That covers a lot: about 96% of those Microsoft incidents hit a single endpoint. It doesn't cover the day the whole provider is down. In [a study of public status pages](https://arxiv.org/abs/2501.12469), services from one vendor often failed on the same day, for one of them more than 80% of the time. Between vendors they saw no correlation. It can still happen: in November 2025 [one Cloudflare outage](https://siliconangle.com/2025/11/18/cloudflare-outage-briefly-takes-chatgpt-claude-services-offline/) took down ChatGPT and Claude together.

So have both if you can: a second endpoint for the normal bad day and a second vendor for the rare one. The second vendor needs far more testing, because now your messages get translated from one API format to another. [A paper from November](https://arxiv.org/abs/2611.15543) ran seven of those translators through made-up streams. 36% of the streams crashed an official OpenAI client library or quietly came out wrong, and all seven had some. LiteLLM was at 29%, on versions far newer than the one I ran.

## Spending the waiting time you have

How should the attempts be split? Say a caller will sit through 10 seconds of silence at the very most. One long try, or several short ones?

The usual answer is "short timeout, more retries". That works if a retry gets a fresh chance. If the request is slow because the prompt is long, the retry is slow as well, and a short timeout kills it every time.

So which one is it? Depends on your prompts. [One paper](https://arxiv.org/abs/2502.11417) sent 1,000 short ones to four hosted models and found almost no link between prompt length and time to first token. [Another](https://arxiv.org/abs/2608.13573), with billions of real requests to open models, saw the wait grow mainly with input length. I simulated both ends and a mix.

This is only about requests that hang. A 500 comes back fast, so there's nothing to simulate: retry it on the backup straight away.

2% of requests hang forever, in clusters, the way incidents do. Healthy ones take 0.7 seconds at the median and 2.5 at p95. All made up, and real ones can be a lot slower, so plug in your own.

^ Turns lost per 10,000, out of a 10 second budget
| Plan | Slow by bad luck | 30% comes back on a retry | Just as slow every time |
|---|---|---|---|
| 1 try, 10 s | 202 | 203 | 203 |
| 2 tries, 5 s, same endpoint | 63 | 65 | 115 |
| 2 tries, 5 s, main then backup | 7 | 8 | 61 |
| 5 tries, 2 s, same endpoint | 8 | 18 | **874** |
| 5 tries, 2 s, main and backup in turn | 1 | 12 | **861** |
| **Second request to the backup after 2.5 s, first answer wins** | **5** | **4** | **7** |

What I read in it:

- **Short timeouts are a bet.** They're great on the left and terrible on the right. Your traffic is probably nearer the left, but you don't know until you've looked. Log the prompt length next to the time to first token.
- **Set the first-token timeout above your p99,** measured on your longest prompts. 2 seconds here is even below the p95, so slow answers become lost ones.
- **Change the endpoint, not just the attempt.** With two 5-second tries, that cuts the losses to between a tenth and a half. It does nothing for requests that are slow every time and get killed at 2 seconds: 861 lost against 874.
- **"2% hang, so two tries leave 0.04%" is too kind.** It assumes hangs are independent. With the clusters I made up, two tries at the same place lose about 16 times more than that.
- **Racing two requests is the only plan that holds up in every column,** because it never kills the first one. It sends 7% more requests here. Start the second one at your own p95. If your p95 is 6 seconds and you copy my 2.5, you'll be sending a lot more than 7%. Google described this as [hedged requests](https://research.google/pubs/the-tail-at-scale/) in 2013. With LLMs you may pay for both answers, so cancel the loser.

Four rules on top:

1. **Only retry or race before anything has happened.** Once the user has heard half a sentence, or a tool has sent an email, a second attempt makes a mess.
2. **Skip an endpoint that keeps failing.** After a few failures in a row, stop sending it traffic for a minute, then try one request. That's a circuit breaker, and it's the normal answer to failures that come in clusters. My simulation doesn't have one.
3. **Cap retries across all traffic, and add some random delay.** [Google's SRE book](https://sre.google/sre-book/handling-overload/) uses three attempts per request and a 10% retry budget per client. This isn't theory for LLMs either: in [one lab test](https://arxiv.org/abs/2611.13412), a few minutes of extra load left a model server slow for the next 70 minutes in 9 of 12 runs.
4. **Count timeouts in your p99.** A chart that only has the successful requests hides the worst ones.

## What I didn't check

- I ran 1.80.0 only. For the later versions I read the code. If you're on a newer one, run the script and see.
- I tested the Responses API. Chat completions uses a different path, and I didn't look at it.
- The simulation leaves out rate limits, cost and what happens when the backup gets everyone's traffic at once.

[fake-stream.py](/notes/fake-stream.py) is the fake provider and both requests in one file: `uv run --python 3.13 --with litellm==1.80.0 fake-stream.py`, or swap in your version. [retry-budget.py](/notes/retry-budget.py) prints the second table.

## Quick answers

### Does this only affect LiteLLM?

This exact bug, yes. Losing something in translation, no. In the paper above, all seven tools they tested broke some streams. If you route by custom names, check what yours does with a name it doesn't know.

### Can I just read tool calls from the last event?

It works as a safety net, since `response.completed` holds the full answer. You'd still be waiting for the whole reply before the first word, so fix the name as well.

## Sources

- [LiteLLM issue 21090: fake stream drops function calls](https://github.com/BerriAI/litellm/issues/21090)
- [LiteLLM issue 37800: custom deployment names stop streaming](https://github.com/BerriAI/litellm/issues/37800)
- [LiteLLM docs: model cost map fields](https://docs.litellm.ai/docs/proxy/model_cost_map_fields)
- [Testing Conversation Preservation Across LLM APIs, 2026](https://arxiv.org/abs/2611.15543)
- [Chu et al., An Empirical Characterization of Outages and Incidents in Public Services for LLMs, 2025](https://arxiv.org/abs/2501.12469)
- [Enhancing reliability in AI inference services, 2025](https://arxiv.org/abs/2511.07424)
- [Dean and Barroso, The Tail at Scale, 2013](https://research.google/pubs/the-tail-at-scale/)
- [Google SRE Book: Handling Overload](https://sre.google/sre-book/handling-overload/)
